# 2026-12-02 Windows 候选 r2 与通用方法导航

本轮应用实现提交 `7aa3157`。`list_methods` 在每个 smali 方法的签名和行号旁显示最多六个不同调用名，超过时标记截断；这为任意 APK 的代码定位提供简短线索，修改前仍须通过 `read_method` 读取完整代码和文件哈希。它不是针对 Sensor Readout 的专用修复规则。

真实旧包的离线解析中，首轮 Sensor Readout `ReadoutActivity.onTick(Landroid/hardware/SensorEvent;)V` 摘要出现 `ReadoutActivity.setContentView`；此前 v3 Flash 只查看了 `onCreate`，没有读取 `onTick`。这个结果证明导航线索已暴露，**不证明模型会选择正确修改或成功出包**；当前没有为本轮再花费真实模型 tokens。

| 项目 | 当前结果 |
|---|---|
| 单元测试 | 232 项通过，1 条预期的重复 ZIP 条目警告；JUnit SHA-256 `52f40f898552d2093d38abcd5f7af6bace3e3830f13b738e21b42be1f2c374b6` |
| PyInstaller | `build/build-venv` 中 Python 3.10 构建成功；日志 `build/f01-rebuild-2026-12-02-r2.log` |
| `dist/Lazarus-Agent.exe` | SHA-256 `2ca1dff72f03a10b7c36e0ebd29440e560fe1987dde6b9e110f1ed2cbdfd82e0` |
| EXE 无窗口 `--self-test` | 退出码 0，包含 `list_methods` 等 16 个工具；回执 `build/f01-exe-selftest-2026-12-02-r2.json` SHA-256 `d84cd510b3fd8fe62b1b278ebd2fcb4b1d9cb3d9ecbc3056950c340d5c06acf0` |
| 便携环境验证 | 剔除开发机 PATH 后，EXE 自检、内置 Java/ADB/Apktool 和 1261 个环境文件哈希通过；回执 `build/f01-portable-verification-2026-12-02-r2.json` SHA-256 `9146c0ba66928c22bac9024e2f6d51d4978c70f78577ab7cf7f1667476ec5bf6` |
| 环境清单 | `dist/env/manifest.json` SHA-256 `bc37f0957faf49e4a972d4eeb3cb0053cf0a4b8b785d382729f990657e590f52` |

模拟器的[重启后复测](2026-12-02-sensor-emulator-reboot-repeat.md)针对同一历史工作台候选 APK，不是新导航代码的真实模型试验。真实空环境 Windows、Android 16 ARM64 真机、USB 预览、同条件模型对照和最终演示视频仍待验证。
