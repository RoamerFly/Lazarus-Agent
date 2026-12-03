# v0.6.38：模型预算收尾与便携交付复核

## 改动与边界

原流程在模型完成文件编辑、但尚未调用 `build_apk` 时若遇到 token 或轮次上限，只保留草稿并返回错误。v0.6.38 在有实际文件差异时尝试自动回编并校验签名，标记 `completion_mode=automatic-draft`。若回编失败，保留草稿和错误供下一轮续修；没有改动时仍返回原预算错误。自动候选的说明明确写明模型未确认需求完成，工作台继续运行模型外的原包对照验收。

## 可复现检查

| 检查 | 结果与回执 |
| --- | --- |
| Python 回归 | 项目 `build/build-venv` Python 3.10：260 项通过；覆盖自动收尾成功、回编失败保留草稿、工作台未通过时警示。系统 Python 3.11 缺少项目依赖，不能用于该全量测试。 |
| 冻结 EXE 无窗口自检 | `build/f01-v0638-selftest.json`，版本 `0.6.38`，退出码 0；EXE SHA-256 `fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe`。 |
| 本机完整 `dist/env` | `build/v0638-portable-env-verification.json`；1261 文件逐项哈希通过，SDK、Java、Apktool 命令退出码均 0，清除开发机 PATH 和配置后 EXE 自检通过。测试时将 TEMP/TMP 指向 E 盘；未证明 C 盘将满时普通双击的解包能力。 |
| 公开在线 ZIP | `build/f01-v0638-public-portable.json`；624133790 字节、262 文件逐项哈希通过；隔离解压后 EXE 自检和本地服务就绪，未借用主机 SDK/Java。首次使用 Android 组件仍要下载。ZIP SHA-256 `aa5d39fac1c7f825c3683c4425b8e004f90bc0bb82ff5982af4cc2ccdac5a9af`。 |
| 支撑方案 | `交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.38.pdf`；4 页 A4 已逐页渲染检查，SHA-256 `32e100688a6d6214ee1c9cc5e4c11fd1fa91fb701a98adc3b0d1d86592189356`。 |

## 同版 Android 16 案例

`build/f01-v0638-sensor-budget-auto-draft-exe/receipt.json` 保存了同版冻结 EXE 的工作台任务、候选哈希、模型协议调用和独立验收。真实 Flash 的两处 Sensor Readout smali 编辑来自早一轮草稿，来源见 [v0.6.36 草稿记录](2026-12-03-v0636-sensor-flash-draft-emulator.md)。本轮只用本地 `local-budget-stub` 模拟模型预算耗尽：`real_model_calls=0`，协议桩没有编辑文件、没有调用 `finish`；工作台自动标记 `automatic-draft`，签名候选 SHA-256 为 `b0bbf3455a63d887b24327cdbe1b5f3fd4e628119c04696b56ee0af63e90751f`。

在专用 Android 16/API 36 x86_64 模拟器中，独立验收以同一套四步重装基线和候选：点开 Goldfish 3-axis Accelerometer、观察 RESTART、冷启动、再次观察 RESTART。候选四步通过，原 V1 最后一步失败并返回列表；验收状态为 `behavior-verified`。这证明自动收尾的工程交付和该指定行为，**不证明**模型本轮自行完成修改，也不证明任意旧 APK 或 ARM64 真机成功。基于索引恢复传感器的实现仍可能在传感器排序变化时选错项目；真机用户复测与反馈续修待完成。

复跑脚本：`python tools/verify_exe_budget_draft_v0638.py --exe-sha256 fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe --auto-tool-temp`。脚本需要同一真实草稿、专用模拟器组件、空 ADB 设备列表和新的输出目录。第三方 APK、草稿和模拟器回执保存在本机 ignored 目录，不推送公开仓库。
