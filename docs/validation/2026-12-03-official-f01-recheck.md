# F01 官网规则再次核对

核对日期：2026-12-03。只读取公开资源，未使用队伍账号、下载受限模板或上传作品。此记录是对[12 月 2 日核对](2026-12-02-official-f01-submission-audit.md)的增量复核。

| 公开来源 | 本次观察 | 证据边界 |
| --- | --- | --- |
| [F01 公开接口](https://wangxinbei.taiji.com.cn/baseApi/web/business/competition/portal/topics/36) | HTTP 200，9,737 字节，SHA-256 `03fabe0ceb29583f3cb473f8b3a71aa1a473388a2dfe153b0038873a30c8cdbf`；`topicCode=F01`，`submitDeadline=2026-12-15`。附件 526 为公开 PDF；附件 5016 为 597,824 字节 DOCX 申报书模板，`downloadRestrict=1`。 | 公开元数据证明模板存在且受限，不能据此声称已取得模板或完成填写。接口中的简短 `criteria`、`dataEnv` 摘要不替代赛道详情 PDF 正文。 |
| [F01 赛道详情 PDF](https://wangxinbei.taiji.com.cn/baseApi/profile/competition/0/20261021/a3aa6efb63e84d53b8eb16ebb7bb034b.pdf) | HTTP 200，226,552 字节，SHA-256 `8e99f942e2f80203ba1d64e409262a01b332500746a92e218e97027ab2aae4a1`，与上次一致。第 4 页评分权重：场景契合与发展前景 30%、创新性 35%、实施保障 20%、团队情况 15%。实施保障要求从原型、试点到规模化的路径，以及未来 3—5 年规划。 | PDF 是公开赛题规则；具体上传字段仍以登录后的队伍后台为准。 |
| [作品提交页前端脚本](https://wangxinbei.taiji.com.cn/assets/work-submit-mtMZOAzZ.js) | HTTP 200，39,099 字节，SHA-256 `316e568a35b279665eef9839b5e5c8bd81674ff5ddf3a7a93d63d9372f22c00d`，与上次一致。F01 分支提示必填“申报书及支撑材料”压缩包，包内仅 Word、PDF、JPG；“其他材料”可放视频或 PPT，页面写单文件不超过 3 GB。 | 前端提示不证明服务器实际接受或已提交成功；最终以登录后表单、上传校验和回执为准。 |

因此现有[四页方案 PDF](../../交付/2026-12-03-当前版候选/遗留软件复活智能体-F01方案候选-v0.6.31.pdf)只是支撑材料，不能代替受限官方 DOCX。未取得模板前，不生成冒名的正式申报书；已有 Windows ZIP、源码 ZIP 也不放进只接受 Word/PDF/JPG 的必填压缩包。用户重新连接手机后再补同一 APK 的 ARM64 真机证据；官方模板取得后逐页填写并按[正式材料打包说明](../F01-正式材料打包说明.md)校验。
