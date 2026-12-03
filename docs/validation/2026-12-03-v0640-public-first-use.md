# v0.6.40 公开包首次使用边界验证

使用已发布的 Windows 在线 ZIP，在独立目录解压；测试进程清除开发机 Android SDK、Java 和 Lazarus 环境变量，`PATH` 仅保留 Windows `System32`，并设置独立用户数据目录。验收脚本 `tools/verify_public_windows.py` 对公开包逐文件校验后执行 EXE 自检和本地服务检查。

本轮新增首次使用接口检查：`GET /api/runtime` 报告 Android 16 尚未就绪，缺少 `platform-tools`、`emulator`、`build-tools`、`system-image`、`java`，且尚无条款同意记录。随后带本实例令牌发送 `accept_terms=false` 的准备请求，工作台返回 HTTP 400；未生成同意记录或下载目录。测试没有发起组件下载。

结果回执：`build/v0640-public-first-use-verify.json`，SHA-256 为 `aff65c94f7b940fa7715be3a674358da9146fb937e2ae02ae742d32687f11ada`。公开 ZIP SHA-256 为 `e426f29b0beb3c7a5357749fb46d9c1d15b0adaa9896135c3ba8b584e3564c2f`，EXE SHA-256 为 `2d53b0f782082acb936047ced1e0ecccd9712f401a93c5989b8a70f452cee69a`。EXE 自检、服务启动、运行环境查询和未同意条款拦截均通过。

本验证覆盖首次使用时的缺件识别与下载授权边界。另一台空环境 Windows 上的实际官方组件下载、模拟器启动和真实 APK 验证仍需单独验收。
