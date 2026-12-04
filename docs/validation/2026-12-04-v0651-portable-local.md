# v0.6.51 洁净便携副本与本机迁移验证

v0.6.50 的[受控 Flash 试验](2026-12-04-v0650-open-feature-flash.md)证明自动行为预检能发现第 7 步失败，但模型反复读取相同 smali 片段后耗尽预算。本版在通用上下文压缩中保留最近、长度受限且与当前文件 SHA-256 匹配的 smali 阅读周期；失败提示还列出本轮修改文件，帮助模型对照实际失败步骤。此改动只经过离线测试，**没有用 v0.6.51 再次调用模型**。

本版还提供白名单式便携副本生成工具。它从现有 `dist/` 复制 EXE、`_internal/`、环境清单列出的文件、说明和明确选中的样本；不复制个人任务、模型配置、签名材料、输出、运行中的模拟器及缓存。源目录不被删除或移动。当前环境中 WebView2 曾生成 4 个清单外运行文件，生成工具将其排除。实际测试副本位于 Git 忽略的 `build/portable-clean-v0651/`；测试后另生成未启动过、内容清单相同的 `build/portable-clean-v0651-review/`。

| 检查 | 结果 |
| --- | --- |
| Python 回归 | 303 项通过，1 项因当前账户不能创建符号链接而跳过；Windows 重解析属性拒绝逻辑由模拟测试覆盖。 |
| 桌面构建 | v0.6.51 `Lazarus-Agent.exe` SHA-256 `e3c3942fef5286f3c28034d18a3c375f6f3eede2a2381c52562a7e5f3d4cbc68`。 |
| 洁净副本 | 1,707 个文件、4,817,469,362 字节；只明确选入 `Sensor-Readout-2.4.apk`。测试副本与未启动评审副本的清单 SHA-256 均为 `a7cc4b951ecfe4aa7c0abdf8d62b853d778865f9a76a2dcc74c5fb5ad1351b5b`。评审副本没有 `data/`、`temp/`、`output/`、`runtimes/` 或 `models/`。评审副本回执 SHA-256 `da8a04a77c5dc911bceb01e50534bf77bb31a9e95ca86c311008ac4e1a27f6ab`。 |
| 换目录组件与桌面启动 | 在 `build/portable-clean-v0651/` 清除开发 SDK、Java 和 PATH 影响后，环境清单 1,261 个文件和内置 Java、ADB、Apktool 自检通过；该目录另以独立数据目录启动，桌面 API、编辑、Android 16 和 WebView2 就绪，正常关闭，无端口或任务进程残留。自检回执 SHA-256 `14b0d733e0007dc21a9271dcd6f89fd21d35315414f913c9aeba75a18c198154`；启动回执 SHA-256 `f8ee5199220ef0524515f3c7dd49743b43ccf92dfa2e41c4893c91bfec4f6e30`。 |
| 副本内导入和修复 | 从副本内 `old_apk/` 导入 Sensor Readout 2.4，原包在 Android 16/API 36 x86_64 默认策略下拒装；离线规则新包安装和启动成功，导出 APK SHA-256 `7e1a3cebaa3bfc130dbcc4e3065256acbf4026fa031725a7207f2a36869235a8`，模型调用 0。模拟器清理通过。回执 SHA-256 `a0e6592803e5664328dab5710d4778e01a6856329e31f0baacc87c25442110ac`。 |
| 独立重装和基本功能 | 在另一新建专用 API 36 模拟器安装同一导出 APK，设备端安装文件 SHA-256 与导出文件相同；打开加速度 `ReadoutActivity`，目标进程日志未见 `FATAL EXCEPTION` 或 `Fatal signal`，测试后 ADB 无设备。回执 SHA-256 `538f205ae2a262cae02e8e9f5c4b8b064e4bf8c5bb0889d6207d5ec62ffaa438`。 |

从项目根目录复测时，每次使用全新输出路径：

```powershell
python tools/stage_clean_portable.py --out build/新的洁净目录 --sample Sensor-Readout-2.4.apk
python tools/verify_portable_env.py --dist build/新的洁净目录 --receipt build/新的环境回执.json
.\tools\verify_desktop_startup.ps1 -Dist build/新的洁净目录 -Storage build/新的桌面数据 -Receipt build/新的桌面回执.json
python tools/verify_exe_sensor_offline.py --dist build/新的洁净目录 --out build/新的离线回执
```

独立重装入口为 `tools/run_r9_sensor_functional.py`。调用前把 `REVIVER_SDK`、`REVIVER_APKTOOL_JAR`、`JAVA_HOME` 指向洁净副本的 `env/`，把 `F01_R9_FUNCTIONAL_APK` 指向上述离线回执内的 `exported.apk`，并为 `F01_R9_FUNCTIONAL_OUT/LAB/STORAGE` 分别指定全新的 `build/` 路径。测试副本已运行并产生临时数据，评审副本未启动，不含个人状态。

这证明**同一台 Windows 电脑换目录**时，内置运行环境可完成基础流程；并未在一台空环境 Windows 上完成迁移测试。本机没有可用的 Hyper-V 管理权限，因此不能把本轮结果当作第二台机器的验收。x86_64 模拟器也不证明 ARM64 真机或真实传感器数值。第三方样本只留在本机评审候选目录，尚未发布 GitHub Release 或参赛上传包。
