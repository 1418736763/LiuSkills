# SportsMOT 结果提交口径

此参考与 DanceTrack 平级。本地输入事实来自 SportsMOT 上游验收包；官网入口、阶段、条款与评分结果下载于 2026-11-26 通过内置浏览器和真实下载文件核验。采用 `downloaded_artifact` 路径，不能套用 DanceTrack 的 LOGS 口径。

## 事实来源与核验范围

| 项目 | 已知事实 | 来源与状态 |
|---|---|---|
| 本地 test 范围 | 150 个序列、94,835 帧 | 本次上游输入清单与结果包验收，2026-11-26 核对；不是官网日志读数。 |
| ZIP 成员 | 平铺 150 个 `v_*.txt` | 从当次真实成员清单精确匹配；前缀不能代替完整清单。 |
| 行格式 | 10 列 MOT 行：`frame,id,x,y,w,h,score,-1,-1,-1` | 本次已验收包的 score 为 `-1`；技能保留上游格式，不改写结果。 |
| 指标 | HOTA、DetA、AssA、MOTA、IDF1 | 既有用户回传，五项均越高越好；HOTA 主排序，持平可按已约定 IDF1、AssA 择优。 |
| 指标精度 | 下载评分文件以四位小数提供指标；当前提交行 HOTA 显示两位小数 | 2026-11-26，真实评分 ZIP 与对应 Finished UI 行核验。此前用户两位小数回传仍保留原来源，不改标本次下载证据。 |
| 比赛 URL、标题、组织者 | [SportsMOT](https://www.codabench.org/competitions/13077/)；页面标题 `SportsMOT`；组织者 `Wayfarer`（用户名 `wayfarer`） | 2026-11-26，内置浏览器可见比赛页核验。 |
| 提交页与阶段 | [My Submissions](https://www.codabench.org/competitions/13077/#/participate-tab)；阶段 `Test Set of SportsMOT (Ranked by HOTA)`；页面显示阶段结束时间 `Never` | 2026-11-26，加入比赛后可见提交页核验；加载中的 `None` 不是实际阶段。 |
| 结果来源模式 | `downloaded_artifact`；对应行详情 → `DOWNLOADS` → `Output from scoring step` | 2026-11-26，可见 UI 下载操作与实际文件核验。 |
| 评分文件结构 | ZIP 内含 `scores.txt` 与 `metadata`；`scores.txt` 为逐行 `key: value` 数值指标，包含上述五指标 | 2026-11-26，真实下载包核验；完整文件另有其他指标，保留原件，不把数量或字节数当永久格式。 |
| 完成与身份依据 | 对应 UI 行 `Finished`，下载的 `scores.txt` 含有效指标；文件没有 `Scores:` 字典、`Scoring complete` 或 benchmark/split/序列数身份段 | 2026-11-26，UI 与原文件核验。候选、文件名、账号、submission ID 来自 UI 采集绑定，不能声称评分文件独立证明它们或原提交 ZIP 字节。 |
| 配额快照 | 页面曾显示 `Number of submissions used for the day: 0 out of 1`、`Total submissions used: 0 out of 999` | 2026-11-26，当前已参赛账号与上述阶段的实测；不代表所有账号或未来阶段的永久额度，仍需每次读取当前页。 |

## 比赛条款

2026-11-26 通过比赛 Terms 可见正文核对到：提交结果会被保存以供评估；挑战结束时前十名须提交代码以核查作弊；未经事先书面许可不得分发 SportsMOT 数据集；队伍可由一人或多人组成；许可为 CC BY-NC 4.0。提交时仍核对当前版本。

用户已明确要求 SportsMOT 已核同内容条款“直接同意”。在当前已授权评估任务和账号范围内直接接受并加入，不重复询问，也不默认跳过尚未参赛的已有账号；当前会话已给的同内容许可继续有效。用户限定仅已参赛账号时遵守该限制；实质变化另行核对，当前浏览器工具的现场确认硬要求仍优先。这不授权创建或激活新账号。

账号使用范围与是否允许切换按当前用户授权和 `SKILL.md` 的边界处理；不把用户名、邮箱或凭据存入本参考。

## 本地输入与回填

- 使用独立的 SportsMOT manifest 和评估目录。原有日志助手的 `benchmark`、`split`、`expected_sequences` 日志约束只适用于实际提供这些字段的日志；下载证据按解析器已实现的真实契约记录，不能造日志满足它。`expected_members` 可直接绑定上游验收的 150 个真实名称。
- 上游完整帧覆盖由清单和运行收据证明。没有检测输出的帧可以没有 TXT 行，不要求每帧至少出现一个目标。
- 参照包、在线新候选、DTI 等离线候选保留各自 ID、ZIP SHA 和处理属性；不要把内含多个候选 ZIP 的外层合集上传比赛。
- 用户此前手动回传的分数保留原来源。本次通过 UI 下载的评分文件按下载证据归档，不改标 `codabench_ui_logs`；保留原文件 SHA、下载归属、submission ID 绑定和实际读取字段。
- 下载文件中的四位小数使用十进制数读取并保留原精度，另存 UI 两位小数显示；不按 DanceTrack 的一位小数舍入，不以页面显示覆盖文件读数。

## 已验证的取分路径

1. 在正确比赛/阶段按准确文件名与 submission ID 找到 `Finished` 行，记录当前登录身份、页面 HOTA 与观察时间。
2. 打开该行详情。已观察弹窗包含 `DOWNLOADS`、`LOGS`、`FACTSHEET ANSWERS`；选择 `DOWNLOADS`，点击 `Output from scoring step`。
3. 依照当前内置浏览器工具的下载 API 获取真实落盘评分 ZIP，保留原文件及 SHA256。解包前检查成员安全性与 CRC，读取真实的 `scores.txt`；不要把下载名称或成员字节数写成所有提交的固定常量。
4. 按 `key: value` 解析 HOTA、DetA、AssA、MOTA、IDF1，保留十进制四位小数和原始文本；有其他指标时保留原文件及字段。记录 `source=codabench_downloaded_artifact`，具体助手捕获格式见 [ledger-format.md](ledger-format.md)。
5. 将下载控件归属、评分 ZIP SHA、候选提交包本地 SHA、账号、submission ID 和文件名绑定。不要将缺少的文件内身份字段补造，也不构造 `Scores:` 或 `Scoring complete` 来满足日志解析器。

本技能的本地助手已实现并验证 `key_value_scores_txt_v1`，具体 `artifact` SHA/成员、`website_phase` 等捕获字段见 [ledger-format.md](ledger-format.md)。页面分数和下载分数不混成一个来源；阶段依据仍来自 UI，不能称无身份段的评分文件独立证明比赛或阶段。

## 首次官网核验后维护

网站下载方式、容器成员或指标格式变化时，依据新页面和原文件更新本页并注明核验日期及证据类型。实时账号、额度和原始评分文件仍写入本次任务的独立评估记录；本页只保留可复用规则，不保存凭据、具体候选成绩或把一次额度快照变成永久限制。
