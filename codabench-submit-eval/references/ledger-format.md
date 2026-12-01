# 本地文件与账本格式

助手仅使用 Python 标准库，无网络或浏览器代码。网页取分与下载仍通过内置浏览器完成。现有项目已有可靠账本时，可以继续使用原脚本；本助手用于新建任务，不能直接覆盖已有 CSV 模式。当前支持 `ui_logs`、SportsMOT 下载评分 ZIP 的 `key_value_scores_txt_v1`，以及 MOT17 页面 HOTA 的 `mot17_hota_row_v1`；不支持任意页面或下载格式。三种来源保留各自真实证据，扩展边界见 [adding-dataset.md](adding-dataset.md)。

## 1. 输入 manifest

每个比赛和阶段创建独立 JSON manifest 与 state-dir，路径相对该 manifest 所在目录解析。`competition_url` 是稳定比赛入口，不能包含登录令牌或签名下载 URL。以下以 DanceTrack 展示字段格式；SportsMOT 等数据集按各自参考和当前页面填写，不复用示例比赛编号或成员数。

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
  "expected_members": ["从用户验收序列清单填入的真实成员名.txt"],
  "candidates": [
    {"id": "trial-a", "archive": "submissions/trial-a.zip", "offline": false,
     "config_path": "configs/trial-a.json"},
    {"id": "trial-b-dti", "archive": "submissions/trial-b-dti.zip", "offline": true}
  ]
}
```

`expected_members` 可省略；如提供，应为完整成员列表，不能保留上面的说明性示例。它和 `expected_sequences` 同时存在时应一致。按数据集配置 metrics 和真实本地包清单；benchmark/split/序列数在日志模式还用于核对日志，在下载模式不能声称它们已由缺少身份段的评分文件证明。`phase` 是新任务可选的已核 UI 阶段约束，捕获用 `website_phase` 绑定；未配置它的既有冻结 manifest 不自动迁移。每个阶段仍使用独立任务目录。

```text
python evaluation_ledger.py prepare --manifest /absolute/manifest.json --state-dir /absolute/evaluation
```

prepare 检查 ZIP CRC、平铺/相对安全路径、成员哈希与可选成员集合，固定每个候选的绝对文件路径、本地包 SHA 和可选配置 SHA。同内容候选标记 `same_as`，无需重复提交。这个检查不代替上游算法的全帧覆盖和 MOT 数值校验。

state-dir 下创建 `manifest.json`（冻结输入）和 `ledger.json`。重新 prepare 只有内容完全相同才通过，拒绝静默覆盖另一个任务。

## 2. 每次已接收或完成的 UI 捕获

上传后拿到编号就写一个 JSON；尽量使用网站显示时间并标明时区。不要将凭据放入捕获记录。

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

允许状态：`Submitting`、`Submitted`、`Running`、`Finished`、`Failed`、`Cancelled`。各状态均可记录 `website_phase`、`website_time`、`ui_display_scores`、`score_source_precision`；已有阶段与新捕获阶段冲突会被拒绝。拿不到编号时，不假造记录；单独保存 `uncertain` 阻塞说明并先人工对账，禁止直接重传。

Finished 捕获必须从 `log_path`、`raw_log`、`artifact`、`page_scores` 中选且仅选一个，不使用其他来源的空字段占位。下述为 `ui_logs` 示例；日志文件路径相对捕获 JSON 解析。可提供 `scores` 作为浏览器已提取值，助手会与原证据严格比较：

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

在此 `ui_logs` 契约下，Finished 要求存在唯一最终 Scores 字典和 `Scoring complete` 标志；manifest 指定了 benchmark、split、序列数时也须匹配日志。这些要求不是所有数据集的统一评分格式。没有结果的 Running 不会被写成成功，非有限数值和分数冲突会被拒绝。Failed/Cancelled 可附 `error` 说明。

```text
python evaluation_ledger.py record --state-dir /absolute/evaluation --capture /absolute/capture.json
```

同一候选/编号的重复捕获幂等；完成记录不能被后续 Running 降级。不同候选不能共用 submission ID。新尝试只能在上一尝试 Failed/Cancelled 后由用户授权重试，再显式加 `--retry-failed`；旧尝试保留。

## 2a. 下载评分 ZIP 的 Finished 捕获

适用于 [sportsmot.md](sportsmot.md) 的已验证格式。保留上节相同的比赛 URL、候选、文件名、submission ID、实际用户名、Finished 和带时区的观察时间，将日志字段替换为 `artifact`，并提供实际 UI 阶段。以下只展示附加字段结构，路径、SHA 与 UI 显示必须替换为本次真实值，不能原样提交示意文字：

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

- 下载模式必须已有非空的实际观察阶段：首次可由捕获提供 `website_phase`，同一 submission ID 后续捕获可继承已记录阶段，缺字段不会擦除旧值；`website_time`、`ui_display_scores`、`score_source_precision` 也保留已知值。新 manifest 配置了 `phase` 时按该值核对，显式不同阶段会被拒绝。旧冻结 manifest 没有阶段字段时，不能称它已通过 manifest 阶段约束；无论是否配置，评分文件均未提供内部阶段证明，仍须核对当前 UI。
- `artifact.path` 相对捕获 JSON 解析；ZIP SHA 与两个成员 SHA 必须精确匹配。当前解析器要求安全、平铺且恰有 `scores.txt`、`metadata` 两个文件，并核验 CRC，不适用于任意结果 ZIP。
- `scores.txt` 按唯一 `key: value` 解析为十进制数，拒绝重复字段、无效或非有限数值，manifest 所列指标须全部存在。若捕获还带 `scores`，使用文件读出的值，可用四位小数字符串，脚本会与原文严格核对；不要把页面两位显示分放在此处。
- `metadata` 的已验证字段为 `elapsedTime`、`exitCode`、`ingestionElapsedTime`、`ingestionExitCode`；解析器要求评分 `exitCode=0`、ingestion 退出码为 `null` 或 0，并核对有效评分耗时。没有 `Scores:`、`Scoring complete` 或 benchmark 身份段不构成缺日志错误。
- 成功记录的 `source` 为 `codabench_downloaded_artifact`，`evidence_kind` 为 `downloaded_artifact`；五项 `scores` 供计算，`scores_text` 保留文件中原有四位小数字符串。`ui_display_scores` 单独保存页面显示，不能覆盖文件值。
- 原 ZIP 副本保存在 state-dir 的 `evidence/artifacts/`；对应证据 JSON 保留 `artifact`、`artifact_details.members` 中各成员的 SHA、字节数、原始文本及 `all_score_text` 的全部指标。结果文件不含候选名、submission ID 或评估 split 时，身份仍来自可见 UI 与原提交包 SHA 的绑定，不补造身份或评分日志。

仍使用上节相同的 `record` 命令。`verify_finished_evidence` 按证据类型复核原日志、下载评分包或下节的 MOT17 页面行；回填项目表时使用复核结果，不能只相信捕获 JSON 手填的数字。其他页面或下载格式不能伪装成此两成员 ZIP。

## 2b. MOT17 页面 HOTA 的 Finished 捕获

这是比赛10049、`benchmark=MOT17`、`split=test`、`Testing Phase` 的专用解析器，不作为其他比赛默认格式。新 manifest 设置 `metrics: ["HOTA"]`、`primary_metric: "HOTA"`、`tie_breakers: []`、`phase: "Testing Phase"`。实际结果文件清单仍绑定上游包；例如21个TXT是7源视频的3组检测命名副本，不在页面证据中补造视频/帧数。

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

示例数字只演示格式；`raw_row` 必须来自本次准确提交行的原始可见文本，不能按结构化字段反向合成。解析器按空白分词核对编号、完整文件名、日期时间、Finished及其后的HOTA；接受行尾动作图标，不接受空白/非有限分数或缺失的分数字段。HOTA必须为页面原一位小数字符串，位于0–100，不从展示值反推高精度。

- 页面来源记录为 `source=codabench_page_scores`、`evidence_kind=page_scores`，保留 `page_scores`、`observed_page_sha256`、`scores_text` 与 `score_source_precision=1`。`verify_finished_evidence` 会重读原行、核对身份和证据摘要；不需要也不能造 `Scores:` 或评分文件。
- `website_phase` 可由同一编号的先前记录继承，必须为 Testing Phase；UI原字符串与可选 `scores` 若不一致会拒绝。不要把缺失的 DetA、AssA、MOTA、IDF1 等加入该 manifest 后填0；它们留在项目完整表中为空，并在报告里说明未取得。
- 可附 `submitted_metadata` 保存用户所选方法名、速度、检测来源和Online/Offline属性；其中随机/占位速度须标明非实测。脚本原样留存这类元数据与 `score_limitations`，不把速度纳入评分或排名。不要写入邮箱、密码、cookie。
- 该模式只验证本地留存的 UI 行及其与候选的绑定，不证明服务器实际评分ZIP字节，不独立证明benchmark、帧数或其他隐藏指标。已完成记录不被不同分数、编号或来源覆盖。

## 3. 导出和续跑

```text
python evaluation_ledger.py export --state-dir /absolute/evaluation
```

生成由本助手管理的 `evaluation.csv` 和 `summary.json`，按已核验最终指标排名；默认所有指标越高越好，主指标相同保留 `best_ids` 并列。若比赛指标越低越好，manifest 需设置 `higher_is_better: false`，择优项同用此方向；混合指标方向尚不支持，应使用适合该比赛的原项目脚本或经验证的扩展。

下载证据导出的 CSV 使用 `scores_text` 保留原文件精度，MOT17页面来源保留一位HOTA文本；排名摘要保留 `scores_text` 与来源。页面展示值不能代替另有文件提供的高精度指标。

未评行五指标（或当次 metrics）为空。完整内容重复项仅在代表项已完成后继承其 Scores，source 明确为 `identical_content`，没有新的 submission ID；不冒充本轮独立官网回分。证据存于 `evidence/`，原包与用户原有 CSV 不改动。

恢复任务先查 ledger 中已有编号及状态。脚本没有任何自动上传或账户轮换能力，重复运行它不会消耗官网额度。
