$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$out = if ($env:F01_R9_UI_OUT) { $env:F01_R9_UI_OUT } else { Join-Path $root 'build\f01-r9-sensor-ui' }
$storage = Join-Path $out 'storage-playwright'
$port = if ($env:F01_R9_UI_PORT) { [int]$env:F01_R9_UI_PORT } else { 18894 }
$exe = Join-Path $root 'dist\Lazarus-Agent.exe'
$python = Join-Path $root 'build\build-venv\Scripts\python.exe'
$adb = Join-Path $root 'dist\env\android-sdk\platform-tools\adb.exe'
if (Test-Path -LiteralPath $storage) { throw 'Isolated storage exists; inspect the previous run first' }
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    throw 'The isolated port is already in use'
}
New-Item -ItemType Directory -Path $storage -Force | Out-Null
$env:LAZARUS_STORAGE_ROOT = $storage
$env:LAZARUS_MIGRATE_LEGACY = '0'
$env:REVIVER_PORT = [string]$port
$env:REVIVER_MODEL_URL = ''
$env:REVIVER_MODEL = ''
$env:REVIVER_MODEL_KEY = ''
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $root 'build\playwright-browsers'
$launcher = $null
$childId = $null
$runExit = -1
$forced = $false
try {
    $launcher = Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -WindowStyle Hidden -PassThru
    & $python (Join-Path $PSScriptRoot 'run_r9_sensor_ui.py')
    $runExit = $LASTEXITCODE
} finally {
    if ($launcher) {
        $child = Get-CimInstance Win32_Process -Filter "name='Lazarus-Agent.exe'" |
            Where-Object { $_.ParentProcessId -eq $launcher.Id } | Select-Object -First 1
        if ($child) { $childId = [int]$child.ProcessId }
    }
    if ($childId) {
        $active = Get-Process -Id $childId -ErrorAction SilentlyContinue
        if ($active) {
            [void]$active.CloseMainWindow()
            try { Wait-Process -Id $childId -Timeout 25 -ErrorAction Stop } catch { }
            if (Get-Process -Id $childId -ErrorAction SilentlyContinue) {
                Stop-Process -Id $childId -Force -ErrorAction SilentlyContinue
                $forced = $true
            }
        }
    }
    if ($launcher -and (Get-Process -Id $launcher.Id -ErrorAction SilentlyContinue)) {
        try { Wait-Process -Id $launcher.Id -Timeout 10 -ErrorAction Stop } catch { }
        if (Get-Process -Id $launcher.Id -ErrorAction SilentlyContinue) {
            Stop-Process -Id $launcher.Id -Force -ErrorAction SilentlyContinue
            $forced = $true
        }
    }
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) {
        $ownerProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($ownerProcess -and $ownerProcess.Name -eq 'Lazarus-Agent.exe' -and
            $ownerProcess.ExecutablePath -eq $exe) {
            if (-not $childId) { $childId = [int]$ownerProcess.ProcessId }
            Stop-Process -Id $ownerProcess.ProcessId -Force -ErrorAction SilentlyContinue
            $forced = $true
        }
    }
    $devices = & $adb devices
    if ($devices -match '^emulator-5578\s') {
        $name = & $adb -s emulator-5578 emu avd name
        if ($name -match '^ReviverBench36$') { & $adb -s emulator-5578 emu kill | Out-Null }
    }
    $cleanup = [ordered]@{
        run_exit = $runExit
        native_child_pid = $childId
        forced_stop = $forced
        listener_cleared = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue).Count -eq 0
        child_cleared = -not ($childId -and (Get-Process -Id $childId -ErrorAction SilentlyContinue))
    }
    $cleanup | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $out 'cleanup.json') -Encoding UTF8
    $cleanup | ConvertTo-Json -Compress | Write-Output
}
if ($runExit -ne 0) { exit $runExit }
