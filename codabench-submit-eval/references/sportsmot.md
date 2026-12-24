# SportsMOT 结果提交口径

本地输入事实来自 SportsMOT 上游验收包；官网入口、阶段与评分结果下载于 2026-11-26 通过内置浏览器和真实下载文件核验。取分采用 `downloaded_artifact` 路径。

## 事实来源与核验范围

| 项目 | 已知事实 | 来源与状态 |
|---|---|---|
| 本地 test 范围 | 150 个序列、94,835 帧 | 本次上游输入清单与结果包验收，2026-11-26 核对；不是官网日志读数。 |
| ZIP 成员 | 平铺 150 个 `v_*.txt` | 精确成员名取自当次完整清单。 |
| 行格式 | 10 列 MOT 行：`frame,id,x,y,w,h,score,-1,-1,-1` | 本次已验收包的 score 为 `-1`。 |
| 指标 | HOTA、DetA、AssA、MOTA、IDF1 | 既有用户回传，五项均越高越好；HOTA 主排序，持平可按已约定 IDF1、AssA 择优。 |
| 指标精度 | 下载评分文件以四位小数提供指标；当前提交行 HOTA 显示两位小数 | 2026-11-26，真实评分 ZIP 与对应 Finished UI 行核验。用户回传和下载文件可分别标注来源。 |
| 比赛编号、标题、组织者 | `13077`；页面标题 `SportsMOT`；组织者 `Wayfarer`（用户名 `wayfarer`） | 2026-11-26，内置浏览器可见比赛页核验。 |
| 提交页与阶段 | [My Submissions](https://www.codabench.org/competitions/13077/#/participate-tab)；阶段 `Test Set of SportsMOT (Ranked by HOTA)`；页面显示阶段结束时间 `Never` | 2026-11-26，加入比赛后可见提交页核验；加载中的 `None` 不是实际阶段。 |
| 结果来源模式 | `downloaded_artifact`；对应行详情 → `DOWNLOADS` → `Output from scoring step` | 2026-11-26，可见 UI 下载操作与实际文件核验。 |
| 评分文件结构 | ZIP 内含 `scores.txt` 与 `metadata`；`scores.txt` 为逐行 `key: value` 数值指标，包含上述五指标 | 2026-11-26，真实下载包核验；完整文件另有其他指标。 |
| 完成与身份依据 | 对应 UI 行 `Finished`，下载的 `scores.txt` 含有效指标；文件没有 `Scores:` 字典、`Scoring complete` 或 benchmark/split/序列数身份段 | 2026-11-26，UI 与原文件核验。候选、文件名、账号、submission ID 通过 UI 与评分文件绑定。 |
| 配额快照 | 页面曾显示 `Number of submissions used for the day: 0 out of 1`、`Total submissions used: 0 out of 999` | 2026-11-26 的账号与阶段实测；当前数值来自提交页。 |

## 参赛页面

提交入口为 `https://www.codabench.org/competitions/13077/#/participate-tab`，参赛表单和当前状态从比赛页面读取。登录、切号、独立详情和报告页可按任务需要访问；禁止进入任意比赛的 `#/pages-tab` 及其子路由和参数变体。Get Started / Terms 按实际目标 URL 判断；必要步骤只能通过禁页完成时，内部保存断点和实际阻塞，最终仅返回相关包的未完成状态及简短原因。

## 本地输入与回填

- 执行子 Agent 自行定位或创建内部使用的 SportsMOT manifest 和评估目录，不要求主 Agent 提供。日志解析器的 `benchmark`、`split`、`expected_sequences` 从日志读取；下载证据使用其自身解析器。`expected_members` 可绑定上游验收的 150 个名称。
- 上游完整帧覆盖来自清单和运行收据，没有检测输出的帧可以没有 TXT 行。
- 参照包、在线候选、DTI 等离线候选各有 ID、ZIP SHA 和处理属性；多候选合集可取出单个结果 ZIP。
- 用户回传和下载评分文件分别记录来源；下载来源使用 `codabench_downloaded_artifact`，附原文件 SHA、下载归属、submission ID 和实际字段。
- 下载文件中的四位小数使用十进制数读取，UI 两位小数另存。

## 已验证的取分路径

1. 在正确比赛/阶段按准确文件名与 submission ID 找到 `Finished` 行，记录当前登录身份、页面 HOTA 与观察时间。
2. 打开该行详情，可使用弹窗或独立详情、报告页，先确认目标不属于 `pages-tab`。已观察弹窗包含 `DOWNLOADS`、`LOGS`、`FACTSHEET ANSWERS`；选择 `DOWNLOADS`。
3. 通过 `Output from scoring step` 和当前内置浏览器工具的下载 API 获取落盘评分 ZIP；需要下载页或预览页时可正常访问，但不得进入 `pages-tab`。保存原文件及 SHA256，核查成员与 CRC，读取 `scores.txt`；证据仅在禁页提供时，内部保留 `pending_evidence` 及阻塞原因，最终仅返回相关包的未完成状态及简短原因。
4. 按 `key: value` 解析 HOTA、DetA、AssA、MOTA、IDF1，保留十进制四位小数和原始文本；有其他指标时保留原文件及字段。记录 `source=codabench_downloaded_artifact`，具体助手捕获格式见 [ledger-format.md](ledger-format.md)。
5. 将下载控件归属、评分 ZIP SHA、候选提交包本地 SHA、账号、submission ID 和文件名绑定。

本地助手已实现并验证 `key_value_scores_txt_v1`，具体 `artifact` SHA/成员、`website_phase` 等捕获字段见 [ledger-format.md](ledger-format.md)。页面分数和下载分数分别记录，阶段依据来自 UI。

## 首次官网核验后维护

评估时，网站下载方式、容器成员或指标格式的变化仅保存于本轮任务记录，实时账号、额度和原始评分文件也保存于任务记录。仅在用户另行明确要求独立维护本 skill 时，才依据页面和原文件更新本页并注明核验日期与证据类型；评估子 Agent 不顺带维护参考或扩展解析器，参见[维护与评估的边界](adding-dataset.md#维护与评估的边界)。
