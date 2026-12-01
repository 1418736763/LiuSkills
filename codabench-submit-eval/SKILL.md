---
name: codabench-submit-eval
description: "通过内置浏览器将已有结果 ZIP 提交到 Codabench，等待评测、读取或下载评分结果、回填本地成绩并断点续跑。适用于 DanceTrack、SportsMOT、MOT17 及其他 Codabench 结果提交型比赛，按数据集核对格式和指标；不负责训练调参、生成跟踪结果或注册激活站点账号。"
---

# Codabench 自动提交评估

把用户已生成的结果包变成有来源、有提交编号的官网评估记录。完成条件是每个授权候选获得官网完成状态和实际可得指标，或记录明确的失败/额度/人工操作阻塞。仅取得 HOTA 时明确其余指标未取得，不宣称完整多指标评估；上传文件本身不算完成。

## 范围与输入

- 从当前会话和交付目录确定比赛、阶段、待评候选、结果 ZIP、指标、在线/离线属性及本地输出位置。已知的信息直接复用；只询问真正缺失的部分。
- 默认继续当前登录账号。读取用户指定的凭据文件仅用于本次授权登录，不将密码、邮箱清单、会话 cookie、激活链接写入 skill、日志或结果账本。按本次文件实际格式解析，不假设永久固定的账号序号和统一密码。
- 切换账号、给已有账号加入比赛，只在用户已授权的范围内进行。不要因为额度不足就自行扩大账号范围。新建/激活 Codabench 站点账号是另一个任务。
- **用户强制元数据偏好：** 提交页出现 `Method name` 时随机生成方法名；出现 `Speed in Hertz` 时随机填写 1–79 的整数，不再询问速度值。每次新提交生成并保存其值与候选/ZIP/提交编号的映射；中断续跑复用该次已生成的值。账本注明 `source=user_requested_random_metadata_not_measured_FPS`，速度不视为实测 FPS、不用于速度比较或论文结论。此偏好只决定已授权提交的字段填写，不授权额外上传；用户后续明确指定字段值时以最新指令为准。
- 用户已明确要求 DanceTrack、SportsMOT、MOT17 的已核条款“直接同意”：在当前已授权评估或参赛注册任务和账号范围内，条款内容相同时直接接受并申请加入比赛，不重复询问，也不默认跳过尚未参赛的已有账号；会话中已提供的同内容许可继续有效。MOT17 需要主办方审批，注册申请 Pending 不代表已获得提交权限。用户限定“仅已注册/已参赛账号”时优先遵守并跳过未参赛账号。条款发生实质变化时另行核对；此偏好不能覆盖当前浏览器工具明确要求的现场确认，也不授权新建或激活站点账号。
- 本 skill 的创建、测试、审阅不会授权真实官网上传。只在用户要求提交评估时进行外部操作。

## 数据集入口

先按用户当前任务选择对应参考；各数据集地位相同，不把某一个数据集的规则当成全局默认。

| 当前任务 | 按需读取 | 使用方式 |
|---|---|---|
| DanceTrack | [dancetrack.md](references/dancetrack.md) | 已验证比赛入口、test 格式和 LOGS 口径；仍核对当前阶段与额度。 |
| SportsMOT | [sportsmot.md](references/sportsmot.md) | 已验证从对应提交下载评分 ZIP，读取 `scores.txt` 的指标；页面显示精度另存。 |
| MOT17 | [mot17.md](references/mot17.md) | 已验证 Testing Phase、参赛审批状态及提交行一位小数 HOTA；采用 `page_scores`，详情下载可能禁用。 |
| 其他数据集，或已有数据集的另一比赛/阶段 | [adding-dataset.md](references/adding-dataset.md) | 依据当前页面和用户包清单建立对应参考，再执行同一提交与续跑流程。 |

每个比赛和阶段使用独立 manifest、state-dir 与 UI 证据；同名候选、相同分数或相同登录账号都不能把不同数据集的提交记录合并。只有一个数据集的任务不需要加载其他数据集参考。

## 工作流程

1. **核对输入和已完成记录。** 优先使用已有提交清单/回填表；确认包存在、ZIP CRC、成员结构和 SHA256。按完整成员内容去重，跳过已评分的相同结果。未知指标保持空白，同分不能据此判定内容相同。需要新建通用账本时使用下述本地助手。
2. **复用一个主提交页。** 用当前可用的 `mcp__cua_repl.js` 和 `iab`；读取工具文档并发现现有标签页。所有网页操作走可见 UI，不使用终端 HTTP、隐藏 API 或 cookie/令牌操作。浏览器细节见 [browser-workflow.md](references/browser-workflow.md)。
3. **核对比赛与身份。** 按所选数据集参考进入正确比赛的 **My Submissions**，核对标题和阶段，等数据加载完成，再读取实际用户名、每日及总额度。旧页面标题、旧账号快照、加载中的 `CURRENT ACTIVE PHASE: None` 不能作为结论。额度重置时间以网站为准，不假设本地午夜即重置。
4. **逐包上传并确认接收。** 填写方法名、速度、检测来源和在线/离线属性等实际必填元数据；DTI 属离线后处理，使用公开权重不等于使用比赛提供的 Public Detections。元数据处理见数据集参考。文件选择可能立即创建提交，不一定还有 Submit 按钮。每次上传后先确认文件名、提交编号、状态和登录用户名，再处理下一包。将编号立即写入账本。若页面显示已接收，绝不因工具超时再上传相同包。
5. **等待并按数据集来源取分。** 只跟踪本次已知提交编号，用提交表的刷新按钮或正常刷新查询状态；每次长等待不超过 60 秒，并提供有意义的进度。`Finished` 后按参考选择 `ui_logs`（例如 DanceTrack 的 LOGS → Scoring output）、`downloaded_artifact`（例如本次 SportsMOT 用户指定下载结果文件）或 `page_scores`（页面分数字段）。核对对应提交与该来源实际存在的完成证据，不要求所有比赛都有 `Scores:` 或 `Scoring complete`。日志模式短暂显示 `No logs available` 时可等其加载；其他来源应读取对应结果，不因缺日志就判失败。
6. **保存证据后清理新页。** 记录候选 ID、包名、本地包 SHA、网站 submission ID、实际用户名、网站时间/时区、最终指标和真实证据类型。日志模式保存对应原日志；下载模式通过该提交的可见下载控件取文件，记录下载归属、原始文件路径/SHA、容器成员及实际评分字段；页面模式保存字段与该提交行的 UI 绑定。源文件没有包名或编号时如实说明依靠 UI 绑定，不能称已独立核验服务器评分包字节。展示值与高精度值分开保存，不套用其他比赛的舍入口径。详情链接可能同时弹窗并打开 `_blank` 页面，取分后立即关闭本次新增的对应详情页，只保留主提交页和用户原有页面。
7. **回填与结束。** 增量更新当前表，拒绝覆盖冲突分数或另一提交编号，保留原包和原交付表。日志或评分文件可能不含文件名或 submission ID：这些身份来自对应 UI 行的采集绑定，不能称已独立核验服务器评分包字节。最终简报已评/待评数量、最好指标、在线/离线区别和结果表链接；完成的结果页保留为 deliverable，未完成需后续操作的主页面保留为 handoff。

## 停止与续跑

- 上传结果不明确时，先搜索准确文件名并检查运行提示、提交行与额度。仍无法判断是否接收则记为 `uncertain` 并停止重传，避免重复消耗次数。
- `Submitting/Submitted/Running` 保留编号继续跟踪；`Failed/Cancelled` 记录原编号和原因。只有存在明确未接收证据，或用户授权重试已失败项时，才重新上传。失败次数不自动扩大为无限重试。
- 额度耗尽、账号未激活、参赛 Pending/Denied、需要验证码/人工操作或持续网站错误时，保存具体账号状态和阻塞。用户已授权顺序使用其他账号时，记录后跳过不可提交账号，在范围内继续；不要删除旧提交来尝试恢复额度，也不反复注册已 Pending/Denied 的账号。
- 登录/退出遇到 CSRF 失败，先加载正常 GET 页面并重新核对页头身份，再通过可见菜单重试一次。不要刷新 POST 错误页或同时从多个标签页切换共享会话。
- 中断后先对账现有提交编号和文件名，再提交仍未接收的候选。不要把“恢复评估”理解成重新跑算法或重复提交全部候选。

## 本地账本助手

`scripts/evaluation_ledger.py` 只检查本地文件和整理记录，不登录、不访问网络、不提交文件。采用现有项目账本时不强制迁移；新任务可用它初始化、记录已接收任务、核验其实际支持的结果来源和导出排名。

```text
python scripts/evaluation_ledger.py prepare --manifest /absolute/manifest.json --state-dir /absolute/evaluation
python scripts/evaluation_ledger.py record --state-dir /absolute/evaluation --capture /absolute/ui_capture.json
python scripts/evaluation_ledger.py export --state-dir /absolute/evaluation
```

输入格式及幂等规则见 [ledger-format.md](references/ledger-format.md)。同一候选的同一 submission ID 可反复更新状态；更换已失败项的编号需显式 `--retry-failed`，原尝试保留。

助手当前支持 `ui_logs` 的最终 Scores 字典及 `Scoring complete` 日志、SportsMOT 的 `key_value_scores_txt_v1` 下载评分 ZIP，以及 MOT17 的 `mot17_hota_row_v1` 页面 HOTA。后者使用仅含 `HOTA` 的独立 manifest，不用虚构字段补齐五指标。其他页面/下载格式、日志完成标记与混合指标方向需合适的项目工具或经验证的扩展。不能为适配脚本造日志。具体捕获格式见 [ledger-format.md](references/ledger-format.md)，扩展契约见 [adding-dataset.md](references/adding-dataset.md)。
