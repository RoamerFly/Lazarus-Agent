# Sensor Readout 2.4：截图反馈轮的失败记录

日期：2026-12-02。用户选择暂缓重新连接真机，本轮仅在 Android 16 / API 36 x86_64 模拟器进行。模拟器临时设为 1260×2800、480 dpi，以接近先前手机截图的显示尺度；这不等于真机验收。

同一模拟器下，本地规则候选 `installation-floor` 的加速度页可见采样率和 X/Y/Z 图例，但两者重叠。第一轮 Flash 候选（SHA-256 `09405311377eda664f93922725d2ffc3ed319381013f7dda5cf8a2f0765348e8`）的图表底部两项完全不可见。反馈截图来自第一轮候选，保存在本机 `build/f01-p1c-static/flash-first-candidate-feedback.png`；对照截图在 `build/f01-p1c-static/floor-emulator-large-detail.png`。

通过同一个工作台任务继续提交截图和反馈。反馈保留[冻结文本](../science-superpowers/preregistrations/2026-11-29-f01-sensor-feedback.md)的完整要求，并补充实际观察到的“首轮候选已完全不可见，规则对照中重叠”。因此这是基于新模拟器证据的补充试验，不冒充原计划的同设备真机第二轮。

DeepSeek `deepseek-flash` 运行结果：40 次模型请求，供应商返回的用量合计 prompt 1,492,024、completion 17,088、total 1,509,112 tokens；54 次工具调用、2 次工具错误、0 次构建。模型最终找到图表 X 轴标题与图例在底部冲突及高 target SDK 下系统栏遮挡，但只完成一个 smali 文件的部分修改，达到轮次上限；工作台未发布第二轮候选。这是失败，不计入修复成功。

工具轨迹保存在被忽略的 `build/f01-p1c-static/flash-workbench-storage/data/jobs/2ab1f882aeff40dd8d4be6b76f7948fa/feature-candidates/80993387983d45b08a88daaedef99408/agent-trace.json`。改进方向是让通用代码检索直接给出 smali 所属方法和上下文，并限制重复发送的历史证据及模型 token。改进后需要重新验证，不能复用本轮未构建的修改声称成功。

随后在同一任务中做了一次有上限的续修。通用检索已返回 smali 所属方法；模型定位到 `onTick` 用 `setContentView(chartView)` 铺满窗口，开始创建独立系统栏内边距处理类，但仍在构建前达到 token 上限。该次记录为 17 次模型请求、266,241 tokens（上限在完整请求结束后检查，因此略超 250,000）、28 次工具调用、2 次工具错误、0 次构建，仍无第二轮候选。最后一次未构建的两个文件改动保存在本机 ID `da2a27f2e7a043d69029912bb24b26a1` 的工具轨迹里。

为后续继续修复，工作台现在支持按来源 APK 哈希、操作结果和最终文件哈希回放上轮未构建的文本改动，并在同类反馈时保留较长的诊断说明。此恢复机制已用上述真实失败轨迹**离线**复核：两个文件均能从首轮候选重放到记录的哈希。该验证只证明草稿恢复，不证明其能编译或解决底部布局；本阶段停止真实模型调用，待后续有明确复测方案时再用 Flash 验证。

此批通用改进通过 214 项单元测试。重建后的 `dist/Lazarus-Agent.exe` SHA-256 为 `76b5ad5d524200db9a6ad204e83fa887b86c3ee542cd75ecf8d54f222cd316ed`；无窗口便携自检退出码 0，1261 个环境文件哈希通过，内置 Java、ADB 和 Apktool 启动检查均为 0。原始校验结果在本机 `build/f01-p1c-static/portable-after-draft-final.json`。

## 2026-12-02 继续：草稿构建与模拟器实测

工作台用真实失败轨迹恢复了两处草稿修改。接入明确的崩溃反馈后，Flash 再执行 16 次模型请求、260,851 tokens 和 22 次新工具调用，仍在修改前触及预算上限，未发布候选。记录 ID `abc77e7f40f04c0a9aeba0364367a2e9`。因此第二轮 Agent 独立修复依旧判为失败。

离线回放原草稿后可以回编并签名，但在 API 36 模拟器打开加速度详情时崩溃。真实异常为 `IllegalStateException: The specified child already has a parent`，调用栈定位 `ReadoutActivity.onTick(ReadoutActivity.java:234)`。草稿先把 `chartView` 加到 `LinearLayout`，首次采样又调用 `setContentView(chartView)`，重复挂载同一视图。

随后由人工依据这条调用栈删除重复挂载调用，再用同一通用回编工具签名。**这是人工工程补救，不计作 Agent 独立成功。**本地 APK 为 `artifacts/verified/Sensor-Readout-2.4-截图反馈人工补救-Android16模拟器.apk`，SHA-256 `884cd68a333bdbd3fbf08975f08b824d48bee060d653ff6012a7fd4073dddbc4`。专用 API 36 x86_64 模拟器在 1260×2800、480 dpi 下安装、冷启动并进入详情；采样率与 X/Y/Z 图例分开可见，曲线区域两帧间有 1,448 个像素变化，崩溃缓冲区为空。截图和设备回执只保存在本机被忽略的 `build/f01-p1c-static/draft-fixed-*`。ARM64 真机尚未测试这一补救包；模拟器传感器数值可能恒定，仍需真机验证实际读数。

工作台新增通用 `read_stack_frame` 工具：接受异常栈中的完整类名、方法名、Java 行号，在工作区内定位对应 smali 方法和行号，并返回邻近代码与文件哈希，供下一步精确编辑。用上述**真实失败草稿**离线回放调用 `ReadoutActivity.onTick:234`，一次定位到 `smali/.../ReadoutActivity.smali:1391`，返回的片段包含重复的 `setContentView`。这证明定位工具能给出本例的关键证据，但尚未证明模型能独立完成后续修复；本轮不再消耗真实模型调用。

此更新通过 216 项单元测试。新构建 `dist/Lazarus-Agent.exe` 的 SHA-256 为 `3e20fbba32b5627ce56c3d024afcb08362d7e88ca149f4ca53a43a22082db9d2`；无窗口便携自检退出码 0，1261 个环境文件哈希通过，内置 Java、ADB 和 Apktool 启动检查均为 0。原始回执在本机 `build/f01-p1c-static/portable-after-stack-frame.json`。旧构建的哈希和回执仅对应上一阶段，不能代替本次版本。

## 续修上下文压缩试验

在上述草稿和首轮候选不变的前提下，工作台再次收到同一崩溃反馈。此次不重复上传旧截图，实验进程将 Flash 总 token 上限临时收紧为 90,000（生产默认仍为 250,000）。新增预定位工具在模型调用前成功给出 `ReadoutActivity.onTick:234` 的 `setContentView` 片段。Flash 随后执行 8 次请求，供应商返回总计 92,638 tokens（上限在完整请求结束后检查），13 次新工具调用，其中 1 次为预定位，0 次新文件修改、0 次构建；仍未发布候选。原始轨迹 ID 为 `a49acdec1f2941138dfc85ebd15635d2`，保存在本机忽略目录。此结果**仍为 Agent 反馈续修失败**，不可将人工补救包纳入 Agent 成功率。

轨迹显示模型继续搜索已经定位的类和资源，且进入本轮时工作台带入了多条旧的进度与失败提示。后续工程改为只保留有意义的历史对话；恢复草稿且命中异常栈时，把历史进一步收敛到最近两条，并提示先处理直接崩溃、构建复测，再扩大检索。该调整已做离线测试，尚无新的真实模型成功证据。

调整后的 219 项单元测试通过。新构建 `dist/Lazarus-Agent.exe` SHA-256 为 `ec247421a6e0b6f97f80d992d7c7ae46f4000246e0001f30d318f2d7f3c92147`；剔除开发机路径后的无窗口便携自检退出码 0，1261 个环境文件哈希通过，Java、ADB、Apktool 启动检查均为 0。本机原始回执：`build/f01-p1c-static/portable-after-stack-prefetch.json`。本段的 EXE 哈希才对应本段代码，前文哈希属于上一构建。

采用这版上下文压缩后，又以同一草稿进行一次上限为 90,000 tokens 的真实 Flash 续修。模型 6 次请求的供应商总量为 95,484 tokens（prompt 93,717、completion 1,767），12 次新工具调用加 1 次预定位；仍然读取多个已经定位的类和字符串资源，0 次新文件修改、0 次构建、无第二轮候选。失败轨迹 ID `9b21783c85de49ba80c235c31749e083` 保存在本机忽略目录。上下文压缩减少了重复历史，但没有解决模型在构建前过度探索的问题。本批次继续按失败记录，不再连续重复同一真实模型请求。

随后增加通用的**定点崩溃阶段**：仅在恢复草稿且 Java 栈能定位到当前 APK 时，先向模型提供精简提示以及定位、读取、编辑、构建、设备测试工具；模型可用 `expand_scope` 说明缺失证据后开放完整搜索。首次构建前即使扩大范围，模型用量也以 60,000 tokens 为上限；构建后恢复完整工具集与通常预算。工作台的失败提示同步改为明确说明草稿已保留。该机制已通过单元测试，并用无模型 API 的工作台工具调用桩再次跑通草稿恢复、定点编辑、一次回编、Android 16 模拟器安装操作与候选下载；候选及下载 SHA-256 同为 `56bf148222d09abbcade9c345e8c6fc8799fa8f4a05b5d84adff9d2c00794268`。本段仅证明工具链未被限制破坏，**尚无定点阶段的真实 Flash 成功证据**。

定点阶段更新后的 222 项单元测试通过。新建 `dist/Lazarus-Agent.exe` SHA-256 为 `0357371503710cab1808c344974b2e1753d765be9a566eb11e0d2287aa563eaf`；便携验证器剔除开发机路径后自检退出码 0，1261 个环境文件哈希通过，Java、ADB、Apktool 启动检查均为 0。本机回执为 `build/f01-p1c-static/portable-after-focused-stage.json`。这一哈希对应定点阶段代码；前文 EXE 哈希仅对应此前版本。

## 工作台工具链离线回放（模型桩，不计 Agent 成绩）

为区分模型决策失败与工作台工具链故障，在独立任务存储中复制首轮候选与同一失败草稿，由**脚本桩替代模型响应**，实际调用工作台的导入、对话、草稿恢复、`replace_text`、`build_apk`、`test_apk`、`device_action`、`read_runtime_evidence`、`finish` 和候选下载。没有调用模型 API，回执中的 `model_calls=6` 是脚本桩的六次响应，`model_usage.total_tokens=0`；不得与真实 Flash 成绩合并。

脚本桩只对 `ReadoutActivity.onTick:234` 已定位的重复 `setContentView(chartView)` 进行单处修改。工作台完成一次回编签名，在专用 API 36 x86_64 模拟器安装、冷启动并点击加速度传感器；工具轨迹所列调用全部成功。候选 SHA-256 为 `6b66318ae29dca0534b0c155bbef4e9f4cba0e1f01fbe6dbae53be883bba712f`，本地候选文件与工作台 HTTP 下载均同哈希。独立验收报告的 `behavior-verified` **只覆盖首页传感器条目**：脚本提交的断言是首页存在 `Goldfish 3-axis Accelerometer`，原基线也通过该断言，报告比较结果为 `baseline-already-passed`；它不证明详情页排版优于基线。

另将这一候选在模拟器临时设为 1260×2800、480 dpi 重新安装并进入详情。安装和启动退出码均为 0，崩溃缓冲区为空；本机截图 `build/f01-p1c-static/offline-replay-detail-2.png` 可见分开的 X/Y/Z 图例与 `Samplerate: 1/100 ms` 页脚。两帧图表区域有 1,404 个不同像素，说明画面有变化，**不等于真机传感器数值正确**。截图 SHA-256 为 `f5ec5b5d594abcc53a4aefa55bb67271f9c0cd84814fa187d66a52181037cb45`。本机原始回执在 `build/f01-p1c-static/offline-feedback-replay-receipt.json` 与 `offline-replay-device-receipt.json`，模拟器结束后已停止。下一步仍需真实模型自主做出修改，并在 ARM64 真机复测。

## 真实 Flash 修改与模拟器复核

定点阶段以原草稿继续一次真实 Flash。记录 ID `66782e6ad5a4486f8b2cd0b81ee6b372`，5 次模型请求、69,696 tokens（含完整请求越过 60,000 上限）、1 次新的成功 `replace_text`：模型自行删除 `ReadoutActivity.onTick` 中再次执行的 `setContentView(chartView)`。模型未在上限前调用构建，工作台没有发布候选。该草稿与前述人工补救属于独立处理，不把人工修改算作模型动作。

只为判断模型修改是否有效，离线回放**同一工具轨迹**后由脚本触发通用回编签名，不再人工修改 APK 代码。产物 `artifacts/verified/Sensor-Readout-2.4-Flash草稿离线构建-Android16模拟器.apk` 的 SHA-256 为 `34f2847bece7f87b19f34082cfad327872f473459c300f7c0b5310ce3ebe1385`。API 36 x86_64 模拟器在 1260×2800、480 dpi 下安装和冷启动退出 0，点击加速度条目后前台为 `ReadoutActivity`，崩溃缓冲区为空。截图 `build/f01-p1c-static/flash-model-edit-detail-2.png` 可见 X/Y/Z 图例与 `Samplerate: 1/100 ms` 分开显示。它是“模型编辑、离线构建、模拟器验证”产物，**不是工作台自动发布的第二轮候选，也不是 ARM64 真机验收**。

之后增加通用自动构建检查：定点崩溃编辑改变草稿时，在同一轮模型工具调用结束后自动回编；恢复已有修改且旧异常行已不在当前代码中时，在下一次模型请求前先回编。构建结果进入工具轨迹并回传模型；它仍需自行测试与决定 `finish`，构建成功本身不会发布候选。

第一次改进后的真实 Flash 续修（记录 `307c16e144de42cda00a3de849e75093`）仍只重复读取：6 次请求、73,771 tokens、0 次新编辑和构建，失败。第二次直接恢复上述模型已修好的草稿（记录 `f15c7f0bf61840acb1461a88d054b88f`）：自动构建成功，工作台内部候选 SHA-256 `9cc60fedba925974ddca342d1f0b3ba5b901d084ca4047eae0821e3551cb0d7b`；Flash 自主调用 `test_apk`，模拟器安装与启动退出码均为 0，并用 `device_action tap_text` 点击加速度条目，返回界面包含 `Samplerate: 1/100 ms`。该轮 6 次请求、94,423 tokens，在实验进程临时 90,000 上限后结束，未调用 `finish`，所以**仍未工作台发布**。两次轨迹中的两个最终文件哈希完全相同，说明模拟器复核对应同一组模型编辑；不同 APK 二进制哈希来自独立构建。

为避免已有构建和设备操作证据却因预算到达直接丢失结果，工作台再加入一次有界收尾：仅当前修改已构建、相同哈希已安装启动且模型至少执行过一次设备操作时，用简短证据请求模型调用 `finish`。模型必须明确判断候选或证据不足；无设备证据时保持超限失败。此逻辑已用桩测试，但**尚未进行新的真实 Flash 收尾试验**。

当前工程通过 225 项单元测试。对应 `dist/Lazarus-Agent.exe` SHA-256 为 `f8cd4d7f5cc86687ecab2670a819ce9fa0a982b7ec7dd3674aa657d9b67f4ee8`；无开发机 PATH 的便携验证通过，1261 个环境文件哈希通过，自检及内置 Java、ADB、Apktool 退出码均为 0。回执保存在忽略目录 `build/f01-p1c-static/portable-after-auto-checkpoint.json`。模拟器证据不能代替用户稍后连接的 Android 16 ARM64 真机验收。
