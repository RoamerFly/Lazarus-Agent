# v0.6.37：便携临时路径与 Sensor Readout 工作台续修

2026-12-03。上一阶段真实 `deepseek-flash` 对 Sensor Readout 的“记住上次查看的传感器”需求留下两处有效 smali 编辑；首次 EXE 恢复试验因 C 盘空闲 0 字节、Android 工具转用 C 盘纯英文临时路径而失败。[前阶段对照记录](2026-12-03-v0636-sensor-flash-draft-emulator.md)保留原始失败。v0.6.37 的通用工具路径选择改为：尊重显式 `REVIVER_TOOL_TEMP`，否则从便携数据目录所在盘符推导纯英文工具目录，再尝试系统 TEMP。它不包含 Sensor Readout 专用修复逻辑。

## 同一份真实草稿的工作台恢复

先在未修改产品代码的 v0.6.36 EXE 上指定 `REVIVER_TOOL_TEMP=E:\Lazarus-Agent-TestTemp-v0636`，恢复真实 Flash 草稿后，工作台自动构建并由本地**脚本端点**调用 `finish candidate`。脚本没有编辑 APK、没有真实模型推理；工作台随后对原 V1 和候选在 Android 16/API 36 x86_64 专用模拟器独立执行预先固定的四步。原 V1 在冷启动后失败，候选四步通过。v0.6.36 EXE 的该次回执 `build/f01-v0636-sensor-draft-exe-checkpoint-r5/receipt.json` 仅本地保存。

随后构建 `dist/Lazarus-Agent.exe` v0.6.37，SHA-256 `19fb3c998ace1a3af10942ef094023614ea66d4ccacecee9662cd726af124b3c`，147,746,167 字节。用同一隔离任务、同一真实草稿与相同四步，再次通过 EXE 运行工作台；本轮**不设置 `REVIVER_TOOL_TEMP`**，自动创建 `E:\Lazarus-Agent-tool-temp\Lazarus-Agent-work`。C 盘测试期间仍空闲 0 字节。工作台自动恢复两处 Flash 编辑、回编并通过脚本端点结束，独立验收状态 `behavior-verified`：原 V1 安装启动后在最后的冷启动预期失败，候选安装启动与全部四步通过。回执 `build/f01-v0637-sensor-draft-exe-auto-temp/receipt.json` SHA-256 `50e7bab15463a98449d43f421de4ceba956dd180e52b6e48f6c22ef38a7c8e53`。工作台发布 APK SHA-256 `216782cc2613da3df961edca1ff5c19c03c7193c47667b8e6ef21b274927cb22`，本机副本 `artifacts/verified/Sensor-Readout-2.4-Flash续修-v0637工作台-Android16模拟器.apk` 与下载字节一致。

这证明**真实模型写出的草稿可以由同版桌面工作台恢复、自动构建、发布，并通过指定的模拟器行为对照**。最后的 `finish` 是本地脚本协议桩，因此不能称为真实模型独立完成整轮分析、设备操作和结论；Android 16 ARM64 真机也尚未复测。草稿按索引恢复传感器，若传感器消失且别的传感器占用原索引，仍可能打开错误条目。这是后续反馈修复的具体边界。

## 构建与交付验证

- 257 项 Python 测试通过，新增两项检查中文数据目录时优先选同盘英文路径、显式工具路径优先。
- 冻结 EXE 在隔离存储下 `--version` 为 `0.6.37`，受控 `--self-test` 通过。
- `tools/verify_portable_env.py` 逐文件核对 `dist/env` 的 1,261 个文件、4,445,384,925 字节；移除开发机 PATH 后，EXE 的 SDK、Java、WebView2 均来自 `dist/env`，内置 Java、ADB、Apktool 命令退出码为 0。回执 `build/v0637-portable-env-verification.json` SHA-256 `eec82b2025b69f0ae196ccdc1fa0f54abacdf25b7686f987870785ca39aa0bed`。这仍不是另一台空白 Windows 主机的人工验收。
- 本机在线环境候选 ZIP `交付/2026-12-03-当前版候选/Lazarus-Agent-windows-x64-online-v0.6.37.zip` 为 624,133,554 字节，SHA-256 `bfd702c69de016d4b10d76ddaf96b1dbb0bf58791227783596f2899f7be98997`。262 个文件在打包时逐项校验；另在隔离目录解压，自检退出 0、工作台服务就绪，未借用开发机 SDK/Java，固定版 WebView2 随包。此 ZIP 首次使用仍需按需下载 Android 组件；完整 `dist/env` 是本机便携候选，不应误称在线 ZIP 已内置 SDK。

当前 F01 方案 PDF 与公开 GitHub Release 仍绑定 v0.6.31，尚未同步到 v0.6.37。官方申报模板与平台提交回执仍缺；不要把本轮技术回执当成正式投稿收据。

当日后续已[生成同版四页方案并发布 v0.6.37 预发布](2026-12-03-v0637-public-release.md)。上段是本工程验证刚结束时的状态；官方申报模板与平台回执仍缺。
