# v0.6.47 桌面弹窗与启动核验

v0.6.46 的实际页面截图显示“版本与下载”弹窗从页面顶部延伸到接近底部，而主要内容集中在前 300 像素。原因是原生 `dialog` 的上下定位与 `height:auto` 组合撑开了弹窗。`web/workspace.css` 将普通弹窗改为 `height:fit-content`，下载弹窗取消最小高度；诊断和改造弹窗保留专用高度。运行反馈采用完整状态色边框。

使用无头 Edge 加载当前源码页面、注入模拟版本记录后的布局检查：一条记录时，1600×1000 高 306.55 像素，1280×720 高 306.55 像素，390×844 高 331.80 像素，关闭和下载按钮可见，页面无横向溢出。1280×720 下注入 24 条记录，高度限制为 672 像素，内容滚动高度 2047 像素、可见内容高度 567 像素。截图与数值保存在本机忽略目录 `build/modal-layout-check/`；这是布局测试数据，不是 APK 运行结果。Impeccable 机械检查返回空列表。

PyInstaller 6.22.3 构建目录式 v0.6.47 EXE，SHA-256 `b215e506f323cab95bc9981c25831f868babcefb1d0008d63cb1ed200075275a`，其内置 `workspace.css` 与源码哈希一致。`--self-test` 退出 0，返回版本 0.6.47、固定版 WebView2 和内置预览解码器。端口单元测试 5 项通过。隔离存储桌面启动请求 60847，实际监听 58736；后端、首页、编辑能力、API 36 配置、原生窗口及 WebView2 就绪；自然关窗后进程和监听端口已清理，未记录 WebView2 初始化错误。回执在本机 `build/desktop-0647.json`。

公开 Windows ZIP 为 638,011,595 字节，SHA-256 `9afdfacb0dfff64bf0b78404cbe0a7b9d5318aa682f83d03a2149b9db09d83d2`，702 个清单文件。隔离解压后 EXE 自检和服务检查通过，未借用宿主 Android SDK 或 Java；首次下载仍需同意发布方条款。回执在本机 `build/public-0647-smoke.json`。随后完成了[同版 Sensor Readout 页面流程](2026-12-03-v0647-sensor-ui.md)。没有在全新 Windows 主机完成首次下载，也没有原生 WebView 手工视觉验收或真实模型测试。

[v0.6.47 RC1 发布页](https://github.com/RoamerFly/Lazarus-Agent/releases/tag/f01-2026-12-03-v0.6.47-rc1)的标签指向源码提交 `acdd33267c9eda6de1e0fe3b55428cefe33f3da6`。GitHub API 返回 Windows ZIP 资产 ID `826169257`、状态 `uploaded`，远端大小和 SHA-256 与本机一致；公开下载地址经重定向的 HEAD 请求返回 HTTP 200。未重新下载完整 638 MB 文件做二次逐字节校验；本机原 ZIP 已完成隔离解压验收。GitHub 预发布不等于赛事平台提交。
