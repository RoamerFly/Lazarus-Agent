# v0.6.56 行为失败回调聚焦与桌面复核

[v0.6.55 的受控 Flash 试验](2026-12-04-v0655-open-feature-flash.md)已经把第 7 步的失败点击、未改方法体和静态回调候选送给模型，但模型又读了两段类文件，随后达到预测 token 预算，仍未修改借出回调。本版改进**通用行为失败续修流程**：自动预检失败且存在可用的静态点击回调候选时，工作台从当前 APK 精确预读至多两个完整方法及文件哈希，供下一次模型回复使用。该回复优先提供方法读取、精确编辑、构建、结束和扩大范围工具；下一轮恢复常规工具面。候选只作导航，模型仍须判断实际点击绑定并通过设备复测；反射、跨类或原生回调可扩大检索。没有写入雨伞样本专用补丁。

| 检查 | 本机结果与回执 SHA-256 |
| --- | --- |
| 自动测试 | Python 共 351 项，349 项通过、2 项因本机 Windows 符号链接权限跳过；Node 13 项通过。定向测试覆盖失败回调预读、单轮聚焦、下一轮恢复、扩大范围与继续编辑。**这是离线机制验证，尚非真实模型行为成功。** |
| 当前 EXE | `dist/Lazarus-Agent.exe` SHA-256 `d0d037df0f17dd69f76a85738087433e515fa995f2d6b38a3019f85b9fd58f32`；净化副本 EXE 哈希一致。 |
| 当前目录便携自检 | `build/portable-env-0656-r2.json` SHA-256 `98f523b2021e93d3e876d29ac6da247e8d0832740be3693505c951c7e87a356d`。环境清单 1,261 个文件匹配；EXE self-test 与内置 Java、ADB、Apktool 均退出 0；开发 SDK/Java 路径已移除，内置 WebView2 可用，API 36 环境就绪。 |
| 当前目录受控桌面启动 | `build/desktop-0656-r2.json` SHA-256 `3115cf03660c528775db021399ace7b50fbefdc5042bf3d2228c13559a979dbc`。窗口、后端、首页、编辑接口、API 36 与 WebView2 子进程就绪；退出后任务进程和监听端口清理，未做视觉布局验收。 |
| 净化便携副本 | `build/f01-v0656-r2-clean-portable/`，1,706 个文件、4,817,300,692 字节；`old_apk/` 为空，没有随包样本或既有任务状态。复制回执 `build/f01-v0656-r2-clean-portable.receipt.json` SHA-256 `e0d60023afc8b072eb863033cdbcf12b2f5b3c065af97c5463b4d853f55fa35d`。 |
| 净化副本复测 | `build/portable-env-0656-r2-clean.json` SHA-256 `78c2d55d11fe897bfc763e7ca89369e68932a67746543f724aff62d415833b48`，1,261 个文件和内置工具自检通过；`build/desktop-0656-r2-clean.json` SHA-256 `5e1b6b0a4d65d6c8843f045eef8d70dfb7cd46ec1310f41250a386338fc55845`，窗口及 WebView2 启动后正常清理。 |

## 同版真实旧 APK 基础流程

当前 EXE 对 Sensor Readout 2.4 原包在 Android 16/API 36 x86_64 专用模拟器中复现 `INSTALL_FAILED_DEPRECATED_SDK_VERSION`：原包 `targetSdk 17` 低于系统安装门槛 24。工作台用离线兼容规则生成签名包，安装、启动、导出均成功；真实模型请求数为 **0**。流程回执 `build/f01-v0656-r2-sensor-offline/receipt.json` SHA-256 `b492237f51a43d920df5b30ad73f56d698f34c7927288dd1a1b84cfb4c540806`，导出 APK SHA-256 `895f1cd5080f8c70a2ca1df0a0cba7fec7e6cd9606bea8423aa12f642006d6c8`，任务和模拟器均完成清理。

该导出 APK 又在全新 API 36 x86_64 模拟器独立重装，设备安装文件 SHA-256 与导出文件一致，前台进入 `ReadoutActivity`，目标进程范围内未观察到崩溃；设备已停止。独立回执 `build/f01-v0656-r2-sensor-independent/receipt.json` SHA-256 `824bbcc28ebd67088be6c9bb8cce469d604bc70456e971b284e34ccfbe08fc59`。这只支持该样本的安装、启动、进入页面和导出结论，没有核验传感器读数或 ARM64 真机，也不证明 Agent 已完成自然语言功能改造。

上述 JSON 位于本机 Git 忽略的 `build/`。EXE 与净化副本均只在**同一台开发机的隔离目录**检查，尚未在另一台空环境 Windows 复验。最新一次真实 Flash 功能试验仍是 **v0.6.55**，其冻结用例第 7 步失败、候选为待续修草稿；v0.6.56 尚未调用真实模型，也没有本版功能改造通过 15 步的 APK。同版四页候选方案见 `交付/2026-12-04-v0656-当前版候选/遗留软件复活智能体-F01作品方案-v0.6.56.pdf`，证据哈希见同目录 JSON 清单；异机 Windows、Android 16 ARM64 真机、界面视觉布局、非开发者试用、官方申报书与赛事平台回执均待复核。
