# 自制离线行李清单样本

团队为功能改造评测独立编写本目录的 Java、Manifest 和物品清单，不包含第三方应用代码或联网服务。原包 `bag-checklist-forgets-state.apk` 的 SHA-256 为 `fdc76acfb477dbfff63a1ad204865b1d63fe1f49656c31e6479e58b4b1f30e99`。

原包在一次运行中可以标记物品并重置，但状态只在内存中，冷启动会回到“unpacked”。公开需求与步骤在 `tools/f01-bag-checklist-case.json`，另有不传给模型的 `tools/f01-bag-checklist-hidden.json`。原包是否在 Android 16 设备按预期失败，仍须先运行冻结基线复核；本目录本身不代表智能体已修复该问题。

从项目根目录运行 `python tools/build_file_reader_fixture.py --variant bag-checklist --output build/bag-checklist-rebuild.apk` 可以在已有 Android SDK platform JAR、构建工具及 JDK 的环境中重新构建。签名包的 DEX、Manifest、资源表和物品清单可与本目录原包逐项核对；签名 ZIP 的整体哈希可能因构建时间不同而变化。
