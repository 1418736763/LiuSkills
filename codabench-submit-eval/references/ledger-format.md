# 本地文件与账本格式

助手使用 Python 标准库处理本地文件、持久化上传尝试，网页上传、取分与下载通过浏览器完成。可沿用项目已有账本或使用本助手。当前解析器包括 `ui_logs`、SportsMOT 下载评分 ZIP 的 `key_value_scores_txt_v1`，以及 MOT17 / MOT20 的页面 HOTA。三种来源保存各自证据，其他格式见 [adding-dataset.md](adding-dataset.md)。

本文件中的 manifest、捕获 JSON、命令行输入输出、导出表、完整统计、具体账号、编号、证据和续跑记录均由执行子 Agent 自行准备或内部保存，不要求主 Agent 提供或读取，也不直接作为回传内容。此限制不禁止子 Agent 按[用户可见进度](../SKILL.md#子-agent-的用户可见进度)向用户说明阶段、已接收包数、待评分包数和已验证包数等简短摘要；工具输出本身不能代替自然语言进度。子 Agent 最终答复仅返回各测试包的标识、完成状态、已验证评分及必要的简短未完成原因。

下文 `competition_url` 的比赛根 URL 用于账本身份和一致性校验，提交入口为该比赛的 `https://www.codabench.org/competitions/<id>/#/participate-tab`。评估、取证据与下载可按任务需要正常导航，但须遵守[页面边界](browser-workflow.md#页面边界)：禁止访问任意比赛的 `#/pages-tab` 及其子路由和参数变体。

## 路径约定

以下命令中的 `<skill-root>` 是当前实际 `SKILL.md` 所在目录，其余尖括号项替换为本轮实际路径。用带引号的完整路径调用脚本，不依赖安装目录名称或当前工作目录；相对 CLI 参数仍以调用时的当前目录解析。

manifest 中的 `archive`、`config_path` 相对 manifest 所在目录解析；捕获中的 `log_path`、`artifact.path` 相对捕获文件所在目录解析，也可提供绝对路径。账号文件由执行子 Agent 从继承的任务上下文或当前项目配置自行定位，内部输出位置由其自行确定，不要求主 Agent 额外提供，也不要求原项目文件存在。

`prepare` 会将候选与配置路径保存为绝对路径；`received/` 中重放所需的外部证据路径也会规范为绝对路径。这些是运行时记录，不是 skill 的固定路径，但已有 state 不能直接视为跨机器可迁移。更换数据位置时保留旧账本与编号，先核对文件哈希和未决上传，再处理迁移；不能修改冻结 manifest 或另建空账本后直接重传。

## 1. 输入 manifest

JSON manifest 与 state-dir 按比赛和阶段组织，路径相对该 manifest 所在目录解析。`competition_url` 使用稳定的 HTTPS `/competitions/<id>/` 入口。以下以 DanceTrack 展示字段格式；SportsMOT 等数据集按各自参考和当前页面填写。

```json
{
  "competition_url": "https://www.codabench.org/competitions/14885/",
  "metrics": ["HOTA", "DetA", "AssA", "MOTA", "IDF1"],
  "primary_metric": "HOTA",
  "tie_breakers": ["IDF1", "AssA"],
  "benchmark": "DanceTrack",
  "split": "test",
  "phase": "Test Phase",
  "expected_sequences": 35,
  "expected_members": ["子Agent从测试包和已有清单及参考核对后填写的真实成员名.txt"],
  "candidates": [
    {"id": "trial-a", "archive": "submissions/trial-a.zip", "offline": false,
     "config_path": "configs/trial-a.json"},
    {"id": "trial-b-dti", "archive": "submissions/trial-b-dti.zip", "offline": true}
  ]
}
```

`expected_members` 可省略；提供时填入完整成员列表，与 `expected_sequences` 的计数一致。按数据集配置 metrics 和本地包清单。benchmark、split、序列数在日志模式用于核对日志；下载模式的这些信息可来自 UI 和上游清单。可选 `phase` 通过捕获中的 `website_phase` 绑定阶段。

```text
python "<skill-root>/scripts/evaluation_ledger.py" prepare --manifest "<manifest-path>" --state-dir "<state-dir>"
```

prepare 检查 ZIP CRC、平铺/相对安全路径、成员哈希与可选成员集合，保存每个候选的绝对文件路径、本地包 SHA、成员内容 `content_sha256` 和可选配置 SHA。默认同内容候选以 `same_as` 关联代表项，供跳过重复候选或复用代表成绩；`begin-upload` 拒绝重复候选及本账本、上传预留中已使用的内容。修改 ZIP 文件名或压缩方式不会改变成员内容标识。相同文件名的不同内容仍由候选 ID、内容 SHA、包 SHA 和提交编号区分。

`repeat_test` 仅在用户本轮明确要求[同包重复测试](repeat-test.md)时启用；省略、`false`、`null` 或 `{"enabled": false}` 均保持默认内容去重。启用时接受 `true` 或对象，对象可保存 `authorization`、`reason` 及用户本轮原话，空对象按启用处理，也须有本轮明确重复要求。“提交 N 个”“连续 N 次”“测试 N 次”不能推断该要求，也不能从旧批次继承开启状态。启用时同内容关系保存在 `content_duplicate_of`，各候选分别记录本次编号与成绩。

选择 N 次新增提交时按 N 份不同成员内容计数；默认重复候选、历史复用成绩均不能凑入新增包数量。可用内容不足时，将缺口作为相关测试包未完成的简短原因返回，不在执行途中索要补包或追加重复授权，不复制、改名或生成算法结果补足。`record` 仍允许已发生的同包真实提交入账，以及同编号状态和证据补录；该能力只用于保留事实，不改变默认上传限制。

state-dir 下创建 `manifest.json`（输入快照）和 `ledger.json`。重新 prepare 会核对已有快照；输入发生变化时可使用新的 state-dir 保存新任务。

## 上传前预留与接收不明

DanceTrack 必须先由执行子 Agent 按[账号额度规则](dancetrack.md#账号额度筛选与标记)重新读取 `评估账号.txt`、筛除总额度已满的账号并核对页面额度，再为新增提交预留上传。下面的 `begin-upload` 只校验本地身份、防重和持久化意图，不读取账号文件、不核查网站额度、也不写回满额标记；命令成功不能替代这些浏览器流程前置条件。页面确认总额度已满时，由子 Agent 按规则写回并验证，不把该责任交给账本命令。原编号的 `record`、取证及续跑仍允许执行。

每次调用浏览器上传前，先保存上传意图 JSON；`upload_attempt_id` 是本次动作的唯一标识，使用 1–64 位字母、数字、下划线或连字符，以字母或数字开头。`prior_submission_ids` 来自当前账号已加载完成的提交表，不能因表仍在加载而误填空列表。

```json
{
  "competition_url": "https://www.codabench.org/competitions/14885/",
  "candidate_id": "trial-a",
  "filename": "trial-a.zip",
  "account": "实际页面用户名",
  "observed_at": "2026-12-23T17:00:00+08:00",
  "upload_attempt_id": "trial-a-attempt01",
  "prior_submission_ids": [123450, 123451],
  "submitted_metadata": {"offline": false}
}
```

```text
python "<skill-root>/scripts/evaluation_ledger.py" begin-upload --state-dir "<state-dir>" --capture "<upload-intent-path>"
```

仅在此命令成功且上述账号筛选、实际身份与页面额度核验均满足时，才调用一次浏览器上传；本地 `PASS` 或 `upload_reserved=true` 不能作为网站允许提交的证明。助手仅校验候选、包 SHA 和账号字段绑定，默认拒绝内容重复，在 `upload_attempts/<candidate_id>/<upload_attempt_id>.json` 持久保存意图；任务级系统锁防止并发检查同时通过，进程退出后自动释放，该锁不替代账号文件的更新保护。重复尝试 ID、同候选未决意图或 uncertain、已落盘却尚未入账的接收捕获都会阻止下一次预留；更换账号或尝试 ID 不能解除该未决状态。明确重复测试仍须经过这些接收防重检查。

上传超时或暂未确认新增编号时保留原意图并标记：

```text
python "<skill-root>/scripts/evaluation_ledger.py" mark-uncertain --state-dir "<state-dir>" --candidate-id trial-a --upload-attempt-id trial-a-attempt01 --error "Upload response timed out; acceptance not confirmed"
```

恢复时先读原账号和编号基线，在原账号页面核对新编号，再按下一节 `record`；捕获可带同一 `upload_attempt_id`，助手核对账号、候选、文件名及基线外新编号。省略此字段时，仅同候选、同账号的唯一未决尝试可与基线外编号自动关联。记录成功后意图变为 `received`；历史编号或其他账号的记录不会解除未决意图。

`record` 在替换账本前将原接收捕获保存到 `received/<candidate_id>_<submission_id>.json`。若写账本中断，直接将该文件作为 `--capture` 重放，不能重新上传。已知接收编号后，只有本轮明确允许同包重复测试时才为同内容再次上传，使用新的尝试 ID，旧记录保留。未确认接收的意图保持未决，不删除或覆盖它来重试。

## 2. 每次已接收或完成的 UI 捕获

上传后可将编号写入 JSON，网站显示时间与时区通过对应字段保存。

```json
{
  "competition_url": "https://www.codabench.org/competitions/14885/",
  "candidate_id": "trial-a",
  "filename": "trial-a.zip",
  "submission_id": 123456,
  "account": "页面实际用户名",
  "status": "Running",
  "observed_at": "2026-11-26T09:00:00+08:00"
}
```

状态字段接受 `Submitting`、`Submitted`、`Running`、`Finished`、`Failed`、`Cancelled`。各状态均可记录 `website_phase`、`website_time`、`ui_display_scores`、`score_source_precision`、`upload_attempt_id`；脚本核对已有比赛和阶段绑定。未取得编号时使用上节上传意图与 `mark-uncertain`，不编造编号。

首次看到编号时若已为 `Finished`，仍立即执行 `record`，无需等待证据。缺证据的捕获省略 `log_path`、`raw_log`、`artifact`、`page_scores` 四个键，不能用 null 或伪造日志代替。助手保留真实 `status=Finished`，另存 `score_status=pending_evidence`，计入已接收且指标为空。后续用相同候选、账号、编号与有效证据再次 `record`，升级为 `score_status=verified`；不会新增一次提交。已有 verified 成绩及旧账本中有完整证据的 Finished 记录，不会被缺证据或较旧的状态捕获降级。

取分完成的 Finished 捕获通过 `log_path`、`raw_log`、`artifact`、`page_scores` 中的一个字段提供证据，仍严格拒绝多个来源或无效证据。下述为 `ui_logs` 示例，日志路径相对捕获 JSON 解析。可提供 `scores` 保存浏览器已提取值，助手会与原证据比较：

```json
{
  "competition_url": "https://www.codabench.org/competitions/14885/",
  "candidate_id": "trial-a",
  "filename": "trial-a.zip",
  "submission_id": 123456,
  "account": "页面实际用户名",
  "status": "Finished",
  "observed_at": "2026-11-26T09:01:00+08:00",
  "log_path": "trial-a.log",
  "scores": {"HOTA": 68.3, "DetA": 82.0, "AssA": 57.0, "MOTA": 91.8, "IDF1": 72.3}
}
```

`ui_logs` 解析器读取唯一最终 Scores 字典与 `Scoring complete` 标志，并核对 manifest 中指定的 benchmark、split、序列数。Running 等进行中状态保存进度；Finished 无证据时保存编号等待补录，有证据时保存通过数值与原始证据一致性校验的成绩。Failed/Cancelled 可附 `error` 说明。

```text
python "<skill-root>/scripts/evaluation_ledger.py" record --state-dir "<state-dir>" --capture "<capture-path>"
```

同一候选/编号的重复捕获幂等，已完成记录保留其完成状态。submission ID 与候选、账号建立一一绑定。网站已经发生的同一候选新 submission ID 可记录为新 attempt 并保留旧 attempt，不受默认新上传内容去重限制。`--retry-failed` 作为记录兼容参数保留，不授予同包重传许可。

## 2a. 下载评分 ZIP 的 Finished 捕获

适用于 [sportsmot.md](sportsmot.md) 的已验证格式。保存上节相同的比赛 URL、候选、文件名、submission ID、实际用户名、Finished 和带时区的观察时间，将日志字段替换为 `artifact`，并提供 UI 阶段。以下展示附加字段结构，使用时填入对应路径、SHA 与 UI 显示值：

```json
{
  "website_phase": "Test Set of SportsMOT (Ranked by HOTA)",
  "website_time": "本次页面显示的提交时间及其时区",
  "ui_display_scores": {"HOTA": "页面实际显示的两位小数"},
  "score_source_precision": 4,
  "artifact": {
    "path": "downloads/scoring-output.zip",
    "sha256": "实际下载ZIP的64位小写SHA256",
    "parser": "key_value_scores_txt_v1",
    "score_member": "scores.txt",
    "member_sha256": {
      "scores.txt": "实际scores.txt成员的64位小写SHA256",
      "metadata": "实际metadata成员的64位小写SHA256"
    }
  }
}
```

- 下载模式从 `website_phase` 读取实际观察阶段，同一 submission ID 后续捕获可继承阶段；`website_time`、`ui_display_scores`、`score_source_precision` 也保留已有值。manifest 配置了 `phase` 时脚本会核对。评分文件本身的身份信息与 UI 绑定信息分别保存。
- `artifact.path` 相对捕获 JSON 解析；脚本核验 ZIP SHA、两个成员 SHA 和 CRC。此解析器处理安全、平铺且含 `scores.txt`、`metadata` 两个文件的格式。
- `scores.txt` 将唯一的 `key: value` 字段解析为十进制数，校验数值有效性和 manifest 指标集合。若捕获还带 `scores`，脚本会与文件原文比较，支持四位小数字符串。页面显示保存在 `ui_display_scores`。
- `metadata` 的已验证字段为 `elapsedTime`、`exitCode`、`ingestionElapsedTime`、`ingestionExitCode`；解析器要求评分 `exitCode=0`、ingestion 退出码为 `null` 或 0，并核对有效评分耗时。没有 `Scores:`、`Scoring complete` 或 benchmark 身份段不构成缺日志错误。
- 成功记录的 `source` 为 `codabench_downloaded_artifact`，`evidence_kind` 为 `downloaded_artifact`；五项 `scores` 供计算，`scores_text` 保存文件原有四位小数字符串，`ui_display_scores` 保存页面显示。
- 原 ZIP 副本保存在 state-dir 的 `evidence/artifacts/`；证据 JSON 保存 `artifact`、`artifact_details.members` 中各成员的 SHA、字节数、原始文本及 `all_score_text`。候选名、submission ID 和 split 等身份信息通过对应 UI 与原提交包 SHA 绑定。

使用上节相同的 `record` 命令。`verify_finished_evidence` 按证据类型复核原日志、下载评分包或下节的 MOT17 / MOT20 页面行，复核结果可用于回填内部项目表。其他下载格式的解析器扩展属于[独立维护任务](adding-dataset.md#维护与评估的边界)，评估过程中不开发解析器；现有工具无法处理时，内部保存原始证据、断点及具体阻塞，最终仅返回相关包的未完成状态及简短原因。

## 2b. MOT17 / MOT20 页面 HOTA 的 Finished 捕获

按[比赛表](mot17.md)匹配 `benchmark`、比赛 URL 和 `page_scores.parser`。两者均用 `split=test`、`phase="Testing Phase"`、`metrics=["HOTA"]`、`primary_metric="HOTA"`、`tie_breakers=[]`。下例为 MOT17。MOT20 将 manifest 与 capture 的比赛编号改为 `10050`，manifest 用 `benchmark=MOT20`，capture 用 `mot20_hota_row_v1`，分别建账并填写实际包清单和提交行。

```json
{
  "competition_url": "https://www.codabench.org/competitions/10049/",
  "website_phase": "Testing Phase",
  "candidate_id": "trial-a",
  "filename": "trial-a.zip",
  "submission_id": 123456,
  "account": "实际页面用户名",
  "status": "Finished",
  "observed_at": "2026-11-26T15:05:00+08:00",
  "website_time": "2026-11-26 15:05 GMT+8",
  "ui_display_scores": {"HOTA": "64.6"},
  "score_limitations": "只取得页面HOTA，其余指标未取得；按实际观察补充下载禁用或空白详情证据。",
  "page_scores": {
    "parser": "mot17_hota_row_v1",
    "submission_id": 123456,
    "filename": "trial-a.zip",
    "status": "Finished",
    "HOTA": "64.6",
    "raw_row": "123456\ntrial-a.zip\n2026-11-26 15:05\nFinished\n64.6\n"
  }
}
```

`raw_row` 保存本次提交行的原始可见文本。解析器按空白分词核对编号、完整文件名、日期时间、Finished 及其后的 HOTA，也接受行尾动作图标。HOTA 采用页面一位小数字符串，数值范围为 0–100。

- 页面来源记录为 `source=codabench_page_scores`、`evidence_kind=page_scores`，保存 `page_scores`、`observed_page_sha256`、`scores_text` 与 `score_source_precision=1`。`verify_finished_evidence` 会重读原行、核对身份与证据摘要。
- `website_phase` 可由同一编号的先前记录继承，此解析器对应 Testing Phase，并核对 UI 原字符串与可选 `scores`。DetA、AssA、MOTA、IDF1 等未显示指标可在项目完整表中留空。
- `submitted_metadata` 可保存方法名、速度、检测来源、Online/Offline 属性及测量来源。脚本原样保存此元数据与 `score_limitations`。
- 页面证据覆盖本地留存的 UI 行与候选绑定，其他信息可另存原始文件或运行记录。同编号完成记录的分数和证据通过一致性校验保存。

## 3. 导出和续跑

```text
python "<skill-root>/scripts/evaluation_ledger.py" export --state-dir "<state-dir>"
```

生成 `evaluation.csv` 和 `summary.json`，按最终指标排名；默认所有指标越高越好，主指标相同保存 `best_ids` 并列。越低越好的指标使用 `higher_is_better: false`，择优项共用此方向；混合方向可使用项目已有脚本，扩展解析仅限[独立维护任务](adding-dataset.md#维护与评估的边界)。

下载证据导出的 CSV 使用 `scores_text` 保存原文件精度，MOT17 / MOT20 页面来源保存一位 HOTA 文本；排名摘要包含 `scores_text` 与来源，页面显示值另存。

未评行与 `pending_evidence` 行的 metrics 为空；CSV 的 `status` 保存官网状态，`score_status` 区分 `not_ready`、`pending_evidence`、`verified`。摘要的 `received_submission_count` 统计已记录编号，`verified_submission_count` 统计证据完整的取分记录，`pending_evidence_submission_ids` 列出已 Finished 但缺证据的编号；这些编号不进入排名。重复模式另有 `test_finished_submission_count`（官网 Finished 数）与 `test_scored_submission_count`（已取分数）。

导出时优先采用候选自身的最新记录；同内容候选没有自身记录时可复用代表项，来源标记为 `identical_content`，提交编号留空。候选一旦具有自身记录，就按该记录显示进度和成绩。证据存于 `evidence/`。

恢复任务同时检查 `ledger.json`、`upload_attempts/` 与 `received/`：有编号按原编号取分，无编号的未决上传先对账。该脚本处理本地 prepare、begin-upload、mark-uncertain、record 和 export；网页上传与账号切换由浏览器流程完成。
