# v0.6.38 Android 16 同版设备对照实录

录制于 2026-12-03，使用专用 `ReviverBench36` 模拟器（Android 16 / API 36 / x86_64）。Windows 工作台为已发布的 v0.6.38，`Lazarus-Agent.exe` SHA-256 为 `fbff97cf112622dd58fba81c675c123e52de75b58aea5749bfc1310e360eddbe`。两次设备录像分别由 Android `screenrecord` 采集，随后用 FFmpeg 并排排版、加说明文字；画面不是模型调用或工作台操作录屏。

| 设备输入 | SHA-256 | 同一操作后的冷启动结果 |
| --- | --- | --- |
| 原兼容 V1 基线 APK | `45e6c82a116db5ed84a7906e3ecd53a6c68ab0da30d2594459751e3c0d79197e` | 返回传感器列表；原始录像 SHA-256 `6049af241c0dc8a92169a259c9a4f303bb46fef2905f3263829a9bf3c9dbeb73` |
| 真实 Flash 草稿续修候选 APK | `618dcc152a88d7d9f4ce6133610cf9fdf1c966689e82ef1ec4cf557914f4eb9a` | 返回同一传感器详情，仍可见 `RESTART`；原始录像 SHA-256 `ccf5d44ee01fbb42a565d3dc5599628810a907def1aea091bdbc1c6755cef7d7` |

两侧均重新安装、打开 `Goldfish 3-axis Accelerometer` 详情、强制结束进程并冷启动。Android 首次启动的旧版本系统提示由录制脚本识别并点击 `OK`；这一步只处理系统提示，不修改应用。`build/f01-v0638-sensor-device-video-r5/receipt.json` SHA-256 为 `204cc29161a4e2150dcf928b50041e581dd523a6a5eee593f3440a4a1fcf93d3`，保存初始、详情与冷启动界面文字及输入哈希。回执只在本机忽略目录，第三方 APK 不进入 Git。

交付视频为本机 `交付/2026-12-03-当前版候选/重邮GGBond-F01-v0638-同版设备对照.mp4`，SHA-256 `7a699961c82aa44a0bf1cee56b68ade223e03d1c53d877a60a6dea05b4304fdd`，665,542 字节、13.48 秒、1600×900、H.264/AAC。逐帧检查了 2、10、12 秒画面：先展示两侧列表，中间展示冷启动，最后清晰显示左侧列表和右侧详情；片中文字与实际操作一致。视频满足先前核对的可选视频时长及文件大小限制，但不是赛事平台上传回执。

`tools/package_f01_video_candidate.py` 把该 MP4 单独打包为本机 `交付/2026-12-03-当前版候选/重邮GGBond-F01-其他材料视频候选-v0.6.38-7a699961c82a.zip`，ZIP SHA-256 `96c96c34b1219915b269beda1254075e3e124dc1a598bb9814a08ed3ab5e6688`、665,724 字节。包内只有一段名为 `重邮GGBond-F01-Android16设备对照.mp4` 的视频，解包后的 SHA-256 与原 MP4 一致；JSON 校验回执单独存放，不混入 ZIP。

复现入口：`python tools/record_v0638_sensor_comparison.py --out build/<新目录>`。脚本要求 Git 工作区干净、冻结 EXE 与 APK 哈希一致、开始时无其他 ADB 设备；只操作名为 `ReviverBench36` 的 `emulator-5578`。本轮原始素材和回执留在 `build/f01-v0638-sensor-device-video-r5/`。视频证明该指定模拟器上的可见行为，不证明 ARM64 真机、真实传感器读数或任意 APK 自动修复。真实 Flash 编辑及跨轮自动构建的边界见[续修记录](2026-12-03-v0638-real-flash-continuation.md)。
