# Android 16 模拟器加速环境修复记录

2026-11-29，在现用 Windows 11 主机上运行 `emulator.exe -accel-check` 返回 6，说明没有可用的虚拟机加速器；专用 API 36 x86_64 模拟器日志报 `x86_64 emulation currently requires hardware acceleration`，因此本次 Sensor Readout 对照仅完成离线 APK 构建，**没有安装或行为验证**。原包在此前 2026-11-24 的专用模拟器中被默认安装策略拒绝，见 [原包实测](classic-apk-android16.md)。本次不把历史设备结果冒充当前候选结果。

本机固件虚拟化和二级地址转换均可用。管理员检查确认 `HypervisorPlatform` 原为 `Disabled`，当前启动项 `hypervisorlaunchtype` 原为 `Off`。已按 [Android 官方加速说明](https://developer.android.com/studio/run/emulator-acceleration) 启用 Windows Hypervisor Platform，并将启动项改为 `Auto`；系统返回 `restart_needed: true`。管理员原始回执保存在本机忽略目录 `build/f01-p1c-static/whpx-admin-result.json`、`whpx-boot-result.json`。

**尚待重启和复验。** 修改后、重启前 `-accel-check` 仍返回 6，`HypervisorPresent=False`。重启后必须重新核对 `-accel-check` 返回 0、专用 API 36 模拟器 `sys.boot_completed=1`，再重新安装原包和候选、观察界面并形成设备报告。如果复验仍失败，继续排查 Windows 功能与启动日志；不能直接宣布环境修复完成。

工作台已增加启动前加速预检。无加速时立即提示启用 WHPX 并重启，避免进入最长数分钟的模拟器启动等待。Python 3.10 环境下完整单元测试 210 项通过；系统实际无加速状态下预检即时返回明确错误。桌面 EXE 已本地重建，SHA-256 为 `668a3299963c09531aca99e102069b7cb383c3af899a344ac89e30d4819bfa4c`；完整便携环境 1261 个文件校验、EXE 自检及 Java/ADB/Apktool 调用均通过。重启后仍须验证实际模拟器启动，当前 EXE 尚未作为正式竞赛版发布。
