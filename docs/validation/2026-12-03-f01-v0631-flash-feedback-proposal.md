# F01 v0.6.31 支撑方案更新：发布版 EXE 的真实反馈续修

2026-12-03。保留此前 P03 方案 PDF；从同版 EXE、公开 Windows ZIP、Sensor Readout 离线导出包、P03 对照和[真实 Flash 反馈续修](2026-12-03-v0631-exe-flash-feedback-complete.md)回执重新生成 `交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.31-flash-feedback.pdf`。新 PDF 976,374 字节，4 页 A4，SHA-256 `589670cd036124c6f3162d9f0456c4e0b825707d68e3476b9d292b12443830f8`。邻近 JSON 清单记录 30 项来源文件哈希；重新运行生成器所得 PDF 哈希相同。

生成器新增对第三次真实 Flash 试验的 EXE、原包、失败候选、反馈截图、第二轮来源链、真实模型版本与调用、工具轨迹、独立验收和最终 APK 哈希的固定检查。若关键回执或文件发生变化，生成器拒绝输出。生成 PDF 本身不调用模型或重新操作设备。

已用 Poppler 将全部 4 页渲染到本地 `build/f01-v0631-proposal-flash-render/page-1.png` 至 `page-4.png`，逐页目视检查标题、表格、截图、中文段落和页脚，没有观察到重叠、裁切或缺页。文本抽取确认新证据中的 41,196 tokens、`behavior-verified`、DeepSeek Flash 和 ARM64 限制均进入正文。PDF 明确区分：Sensor Readout 的同版离线兼容、计时器的发布版 EXE 真实模型反馈续修、当前源码 P03 同模型对照和历史 Sensor Flash 探索。

此文件是支撑材料候选，不能替代限制下载的官方 F01 DOCX。发布版试验经 EXE 服务接口执行，不冒充原生窗口人工点击录像；Android 16 ARM64 真机、真实传感器与非开发者试用仍待完成。

新 PDF 已以独立文件名放入[同版 GitHub 预发布](https://github.com/RoamerFly/Lazarus-Agent/releases/download/f01-2026-12-03-v0.6.31-rc1/Lazarus-Agent-F01-proposal-v0.6.31-flash-feedback.pdf)。GitHub 公开 REST 回读资产状态 `uploaded`，大小 976,374 字节、摘要 `sha256:589670cd036124c6f3162d9f0456c4e0b825707d68e3476b9d292b12443830f8`，与本机一致。旧 PDF 附件保留为历史版本；此次发布不是赛事平台提交。
