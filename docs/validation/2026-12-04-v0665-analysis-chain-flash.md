# v0.6.65 行李清单分析链续修：公开与隐藏行为通过，工作台仍为草稿

本轮使用**自制离线行李清单 fixture**，从 v0.6.64 未产生新 APK 的分析草稿继续，沿用此前 v0.6.61 已签名、可启动但公开第 5 步失败的候选。冻结输入 `tools/f01-bag-checklist-analysis-chain-v0665.json` SHA-256 `4b2f15ac74c128f9d3d15b86f65621e45e1030ef20b923baa8495130b2409c4d`，绑定历史回执、轨迹和 v0.6.65 EXE 哈希。它是已见任务的开发回归，不能代表任意旧 APK 或跨样本留出能力。

| 核对项 | 本机结果 |
| --- | --- |
| 执行回执 | `build/f01-v0665-bag-analysis-chain-live/receipt.json` · SHA-256 `1ac13776daf0b33c0eb899466b7b1dc340d8950978e40b4460bae5097e07052b`。v0.6.65 EXE SHA-256 `1de1388c7d32924894eb43d5f9aaa016e3550050acbdabe7047b47edb585f0c7`。 |
| 模型与构建 | DeepSeek Flash 4 次请求、服务报告 23,930 tokens；1 次构建成功，生成签名候选。 |
| 候选 APK | `build/f01-v0665-bag-analysis-chain-live/candidate.apk` · SHA-256 `b6824edcd472a90ac33b126002b2dba06578da2f23d4e167b4cc2b40860801b1`。验收报告中的 Android 16 x86_64 设备安装哈希与它一致。 |
| 公开行为复测 | `build/f01-v0665-bag-analysis-chain-live/acceptance.json` · SHA-256 `afef99add230bb1ea3a53934c7d2500fd193c77d33cb0f0b9c323f348033c30f`。基准候选在第 5/16 步失败；本轮候选 **16/16 步通过**，报告状态 `behavior-verified`。 |
| 隐藏行为复测 | `build/f01-v0665-hidden-eval/receipt.json` · SHA-256 `1bc06ca5ef4b3f0ca60ceb27ebad85bf5db1ffea32eef59392b70222fe214c3b`。独立 agent 在 Android 16 x86_64 私有模拟器重装候选，**9/9 步通过**，包含两次冷启动和 `Reset all`；安装哈希仍为 `b6824edcd472a90ac33b126002b2dba06578da2f23d4e167b4cc2b40860801b1`。本项模型调用 0 次，测试后模拟器已停止。 |
| 工作台正式状态 | 回执为 `outcome=needs_input`、`draft=true`、`workbench_acceptance_passed=false`。模型在预算耗尽前没有确认任务完成，因此程序将 APK 保持为可下载的待验证草稿；独立设备行为通过不等于工作台正式验收通过。 |

公开 16 步包括打包、冷启动状态保持与重置等预先固定的操作，本轮第一次跨过先前失败的第 5 步。隐藏 9 步另外覆盖 Notebook 打包、冷启动保持及重置后清空。候选和三份回执已按原字节复制到本机 `artifacts/verified/`，其中 APK 名为 `离线行李清单-v0.6.65-Android16-公开16步及隐藏9步.apk`；该目录不进入 Git。两组行为复测均在 Android 16 x86_64 模拟器完成，**不代表另一台空环境 Windows、Android 16 ARM64 真机或其他真实旧 APK 通过**。工作台仍把本候选标为待验证草稿，需继续完成正式状态确认。
