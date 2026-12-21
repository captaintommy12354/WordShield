# Reddit 推广自动化执行记录

## 2026-09-30 09:03 (GMT+3) 执行
- 命令：`python tools/promote/post_reddit.py --dry-run`
- 结果：成功生成草稿 `tools/promote/outbox/2026-09-30.md`
- 目标 sub：r/SideProject
- **安全校验：通过 ✅**（无报警）
- 进度：已发 0 / 共 7 个 Reddit 帖（sideproject/privacy/selfhosted/localllama/prompteng/windows11/productivity 全部待发）
- HN/PH/AlternativeTo 草稿在 `tools/promote/content_library.json` 的 `manual[]`，需手动发布。
- 本自动化仅生成草稿，未运行 --post（遵守防封号规则）。

## 2026-10-03 09:05 (GMT+3) 执行
- 命令：`python tools/promote/post_reddit.py --dry-run`
- 结果：成功生成草稿 `tools/promote/outbox/2026-10-03.md`
- 目标 sub：r/SideProject
- **安全校验：通过 ✅**（无报警）
- 进度：已发 0 / 共 7 个 Reddit 帖（sideproject/privacy/selfhosted/localllama/prompteng/windows11/productivity 全部待发）
- HN/PH/AlternativeTo 草稿在 `tools/promote/content_library.json` 的 `manual[]`，需手动发布。
- 本自动化仅生成草稿，未运行 --post（遵守防封号规则）。

## 例行结论
- 每次运行默认只 dry-run，产出一份 outbox 草稿供审阅。
- 待发清单稳定 7 个 sub，尚未真正发过帖。
- outbox 目录：2026-09-27, 09-30, 10-03, 10-06（每日一份草稿）

## 2026-10-06 09:02 (GMT+3) 执行
- 命令：`python tools/promote/post_reddit.py --dry-run`
- 结果：成功生成草稿 `tools/promote/outbox/2026-10-06.md`
- 目标 sub：r/SideProject
- **安全校验：通过 ✅**（无报警）
- 进度：已发 0 / 共 7 个 Reddit 帖（sideproject/privacy/selfhosted/localllama/prompteng/windows11/productivity 全部待发）
- HN/PH/AlternativeTo 草稿在 `tools/promote/content_library.json` 的 `manual[]`，需手动发布。
- 本自动化仅生成草稿，未运行 --post（遵守防封号规则）。

## 2026-12-20 23:40 (GMT+3) 执行
- 命令：`python tools/promote/post_reddit.py --dry-run`
- 结果：成功生成草稿 `tools/promote/outbox/2026-12-21.md`
- 目标 sub：r/SideProject
- **安全校验：通过 ✅**
- 进度：已发 0 / 共 7 个 Reddit 帖（sideproject/privacy/selfhosted/localllama/prompteng/windows11/productivity 全部待发）
- 附加动作：扫描 v1.14.0 代码包（免费版收紧至 10 条），发现 content_library.json 全部推广文案仍写"100 prompts"且 download 链接停留在 v1.13.9，已就地修正：
  - 10 处"免费版 100→10"文案修正（posts[] 6 条 + manual[] HN/PH/AlternativeTo 4 条），"100% local"保留
  - download 链接 v1.13.9 → v1.14.0
  - JSON 校验通过，重跑 dry-run 草稿已变为"latest 10 prompts"
- HN/PH/AlternativeTo 草稿在 `tools/promote/content_library.json` 的 `manual[]`，需手动发布。
- 本自动化仅生成草稿，未运行 --post（遵守防封号规则）。
