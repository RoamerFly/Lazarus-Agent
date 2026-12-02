# v0.6.31 发布版 EXE 的 Flash 截图反馈试验

## 冻结范围

在无真机连接时，用任务专用 Android 16 / API 36 x86_64 模拟器测试同版发布 EXE。第一轮由本地协议桩故意只汉化按钮，产生能安装、能启动但点击后仍显示英文提示的失败候选和实际设备截图；第二轮才把同任务用户反馈及截图发送给 DeepSeek `deepseek-flash` 非思考模式，设定 20,000 个供应商返回 token 的前置调用上限。不重复试验或择优重跑。本次脚本冻结提交为 `66878e8bdaef60174231910c4673aeda8bc2a871`，EXE SHA-256 为 `968b3855183f13d6fb90c77d558bef52603a0de727dd92cd29fd9a3c129df456`。

## 观测结果

- 第一轮候选 SHA-256 为 `527906999e63ac572bc65bf8634537e0d968267db0cd19a9e8ab22fe5cc1ce9b`，可安装、可启动，功能验收失败，状态 `incomplete`；已验收 APK 下载被 HTTP 409 拒绝。实际设备截图 SHA-256 为 `c1ca2148074e993f7c39fe5d8fd0d1f14b3189bf44b0b629a8eedd0256991510`。
- 第二轮有 5 次真实 Flash 响应，供应商返回用量共 20,717 tokens。模型工具轨迹依次为 `search_text`、`list_files`、`read_text`、`read_method`、`read_text`、`replace_text`、`build_apk`。模型将 `active_message` 的 `Brew %1$d started` 改为“第%1$d次计时已启动”，保留格式化占位符；`build_apk` 返回成功及构建后 SHA-256 `1c21b9a40d27782a2c3a1abc5682d7c7dd948b7ecbd743ed99ab0b661e99e77e`。
- 下一次模型请求触及前置调用上限，第二轮在 `test_apk` 和 `finish` 前停止。工作台未发布第二轮候选 APK，也没有第二轮独立验收结果；构建中间件随失败清理，因此上述构建哈希没有可交付文件。本次**不能记为真实模型反馈修复通过**。之前的本地协议桩测试已验证同一语义改动通过独立验收，但那是不同试验。
- 本地 `build/f01-exe-feedback-flash-v0631/receipt.json` SHA-256 为 `6fd583868685dffd27e6f428d7a922e5452512a32ef816bb1162d7b85ec5a710`；第二轮原始工具轨迹 SHA-256 为 `cb7f1d1d4a7ba5567c77a5aa740ecd739abecdbdef1cef277468`，差异文件 SHA-256 为 `395df8f2dd5dccdb2de38cb266ee855b73df069fe402ffd3894d7a741d6ddc20`。原始产物留在被忽略的本地 `build` 目录。扫描其中 26 个文本文件，未发现 Key 原文。

## 工程结论

发布版能把模拟器截图送入真实模型对话，模型可依据反馈定位并修改资源、调用回编。完整的真实模型续修验收仍未完成；本次的失败点是试验设定的 20,000 token 上限使后续模型调用中断，不能据此认定 APK 功能失败。后续应先控制发送给模型的上下文体积，再进行一次冻结的端到端实测；继续保持调用次数上限，并单独记录最终 APK、签名和设备行为。
