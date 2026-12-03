# GitHub Releases 清理与本地验证阶段

2026-12-03，按项目负责人要求，先停止公开版本交付，仅保留本地工程验证。通过仓库所有者凭据列出 `RoamerFly/Lazarus-Agent` 的 37 个 Release；清单保存在本机 Git 忽略目录 `build/release-inventory-before-cleanup.json`。随后删除这 37 个 Release 及其附件，重新查询 GitHub API 返回 0 个 Release，回执在本机 `build/release-inventory-after-cleanup.json`。Git 提交、`main` 分支和 36 个远端标签保留；`git ls-remote --tags` 的 43 行包含 7 行附注标签的展开对象，不能当成 43 个标签。标签不是可下载 Release。没有修改本机 `dist/`、`old_apk/`、`交付/` 或验证数据。

README 已改为本地入口。旧验证记录中曾经公开的 Release URL 只表示历史发布事实，现已失效，不可作为当前下载地址；当前候选 EXE、Windows ZIP、试验 APK 和材料均在本机 Git 忽略目录。重新公开发布前应完成同版功能改造与反馈续修、完整首次使用、目标真机以及参赛材料复核。
