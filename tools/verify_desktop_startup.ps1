param(
    [int]$Port = 0,
    [string]$Dist = 'dist',
    [Parameter(Mandatory)][string]$Storage,
    [Parameter(Mandatory)][string]$Receipt,
    [switch]$ExpectFallback
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$distPath = if ([IO.Path]::IsPathRooted($Dist)) { [IO.Path]::GetFullPath($Dist) } else {
    [IO.Path]::GetFullPath((Join-Path $root $Dist))
}
$exe = Join-Path $distPath 'Lazarus-Agent.exe'
$storagePath = [IO.Path]::GetFullPath((Join-Path $root $Storage))
$receiptPath = [IO.Path]::GetFullPath((Join-Path $root $Receipt))
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'EXE missing' }
if (Test-Path -LiteralPath $storagePath) { throw 'Isolated storage already exists; choose a new path' }
if (-not $ExpectFallback) {
    $probe = [Net.Sockets.Socket]::new([Net.Sockets.AddressFamily]::InterNetwork,
                                      [Net.Sockets.SocketType]::Stream,
                                      [Net.Sockets.ProtocolType]::Tcp)
    try {
        $probe.ExclusiveAddressUse = $true
        $probe.Bind([Net.IPEndPoint]::new([Net.IPAddress]::Loopback, $Port))
        if ($Port -eq 0) { $Port = ([Net.IPEndPoint]$probe.LocalEndPoint).Port }
    } catch {
        throw "Port $Port cannot bind to loopback: $($_.Exception.Message)"
    } finally {
        $probe.Dispose()
    }
} elseif ($Port -eq 0) {
    throw 'Fallback check requires a preferred port'
}
$requestedPort = $Port
$actualPort = $Port
New-Item -ItemType Directory -Path $storagePath -Force | Out-Null
New-Item -ItemType Directory -Path (Split-Path -Parent $receiptPath) -Force | Out-Null
$env:LAZARUS_STORAGE_ROOT = $storagePath
$env:LAZARUS_MIGRATE_LEGACY = '0'
$env:REVIVER_PORT = [string]$Port
$env:REVIVER_MODEL_URL = ''
$env:REVIVER_MODEL = ''
$env:REVIVER_MODEL_KEY = ''
$launcher = $null
$desktopId = $null
$failure = $null
$configOk = $false
$indexOk = $false
$editingReady = $false
$api36Ready = $false
$windowTitle = ''
$windowHandle = 0
$webviewProcessObserved = $false
$forcedStop = $false
try {
    $launcher = Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -WindowStyle Hidden -PassThru
    $desktopId = [int]$launcher.Id
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        if ($ExpectFallback -and $desktopId) {
            $ownedListener = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
                Where-Object { $_.OwningProcess -eq $desktopId -and $_.LocalAddress -eq '127.0.0.1' } |
                Select-Object -First 1
            if ($ownedListener) { $actualPort = [int]$ownedListener.LocalPort }
        }
        try {
            $config = Invoke-RestMethod -Uri "http://127.0.0.1:$actualPort/api/config" -TimeoutSec 2
            $page = Invoke-WebRequest -Uri "http://127.0.0.1:$actualPort/" -UseBasicParsing -TimeoutSec 2
            $configOk = $config.desktop_protocol -eq 1
            $indexOk = $page.StatusCode -eq 200 -and $page.Content -match 'Lazarus Agent'
            $editingReady = [bool]$config.editing_ready
            $api36Ready = [bool]$config.targets.'36'
        } catch { }
        if ($desktopId) {
            $active = Get-Process -Id $desktopId -ErrorAction SilentlyContinue
            if ($active) {
                $windowTitle = [string]$active.MainWindowTitle
                $windowHandle = [int64]$active.MainWindowHandle
            }
        }
        if ($configOk -and $indexOk -and $desktopId -and $windowHandle -gt 0 -and
                (-not $ExpectFallback -or $actualPort -ne $requestedPort)) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not ($configOk -and $indexOk -and $desktopId -and $windowHandle -gt 0)) {
        throw 'API, index or native window did not become ready in 45 seconds'
    }
    # A native handle can precede the asynchronous WebView2 controller. Let it
    # initialize before closing the window or the host records E_ABORT.
    Start-Sleep -Seconds 8
    for ($probe = 0; $probe -lt 12 -and -not $webviewProcessObserved; $probe++) {
        $webviewProcessObserved = @(Get-CimInstance Win32_Process -Filter "name='msedgewebview2.exe'" |
            Where-Object { $_.CommandLine -and $_.CommandLine.Contains($storagePath) }).Count -gt 0
        if (-not $webviewProcessObserved) { Start-Sleep -Seconds 1 }
    }
} catch {
    $failure = $_.Exception.Message
} finally {
    if ($desktopId) {
        $active = Get-Process -Id $desktopId -ErrorAction SilentlyContinue
        if ($active) {
            [void]$active.CloseMainWindow()
            try { Wait-Process -Id $desktopId -Timeout 20 -ErrorAction Stop } catch { }
            if (Get-Process -Id $desktopId -ErrorAction SilentlyContinue) {
                Stop-Process -Id $desktopId -Force -ErrorAction SilentlyContinue
                $forcedStop = $true
            }
        }
    }
    if ($launcher -and (Get-Process -Id $launcher.Id -ErrorAction SilentlyContinue)) {
        try { Wait-Process -Id $launcher.Id -Timeout 10 -ErrorAction Stop } catch { }
        if (Get-Process -Id $launcher.Id -ErrorAction SilentlyContinue) {
            Stop-Process -Id $launcher.Id -Force -ErrorAction SilentlyContinue
            $forcedStop = $true
        }
    }
    Start-Sleep -Seconds 2
}
$log = Join-Path $storagePath 'data\logs\desktop.log'
$shutdownLogged = (Test-Path -LiteralPath $log) -and
    [bool](Select-String -LiteralPath $log -Pattern 'Application shutdown complete' -Quiet)
$webviewInitError = (Test-Path -LiteralPath $log) -and
    [bool](Select-String -LiteralPath $log -Pattern 'WebView2 initialization failed' -Quiet)
$taskProcesses = @(Get-CimInstance Win32_Process -Filter "name='Lazarus-Agent.exe'" |
    Where-Object { $_.ProcessId -eq $desktopId })
$taskWebViews = @(Get-CimInstance Win32_Process -Filter "name='msedgewebview2.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.Contains($storagePath) })
$listener = @(Get-NetTCPConnection -LocalPort $actualPort -State Listen -ErrorAction SilentlyContinue)
$receiptData = [ordered]@{
    schema = 1
    exe_sha256 = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
    requested_port = $requestedPort
    isolated_port = $actualPort
    fallback_observed = $actualPort -ne $requestedPort
    isolated_storage = $storagePath
    backend_ready = $configOk
    index_ready = $indexOk
    editing_ready = $editingReady
    api36_ready = $api36Ready
    desktop_pid = $desktopId
    window_title_observed = $windowTitle
    window_handle_observed = $windowHandle
    bundled_webview_profile_created = Test-Path -LiteralPath (Join-Path $storagePath 'data\desktop-webview2')
    webview_process_observed = $webviewProcessObserved
    webview_initialization_error_logged = $webviewInitError
    server_shutdown_logged = $shutdownLogged
    task_owned_processes_and_listening_port_cleared = $taskProcesses.Count -eq 0 -and $taskWebViews.Count -eq 0 -and $listener.Count -eq 0
    forced_stop = $forcedStop
    visual_layout_verified = $false
    failure = $failure
}
[IO.File]::WriteAllText($receiptPath, ($receiptData | ConvertTo-Json -Depth 5),
    [System.Text.UTF8Encoding]::new($false))
Write-Output ($receiptData | ConvertTo-Json -Compress -Depth 5)
if ($failure -or -not $configOk -or -not $indexOk -or -not $windowHandle -or
        -not $webviewProcessObserved -or $webviewInitError -or -not $shutdownLogged -or
        -not $receiptData.task_owned_processes_and_listening_port_cleared -or
        ($ExpectFallback -and -not $receiptData.fallback_observed)) { exit 1 }
