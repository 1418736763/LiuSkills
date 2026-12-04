# MOT17 参赛注册与评估入口

此参考与 DanceTrack、SportsMOT 平级。`verified_date: 2026-11-26`；已通过内置浏览器完成 MOT17 实际上传、提交行 HOTA 取分和详情可用性核对。证据类型为 `page_scores`，没有下载评分文件。不保存邮箱、用户名、具体候选成绩或凭据清单。

## 已核对的入口与条款

| 项目 | 已验证事实 |
|---|---|
| 比赛 | [MOTChallenge-17 (MOT17)](https://www.codabench.org/competitions/10049/)；组织者 `motchallenge`。 |
| 注册/提交入口 | [My Submissions](https://www.codabench.org/competitions/10049/#/participate-tab)。 |
| 许可 | Terms 正文为 [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.en)：按作者要求署名、不得用于商业用途，改编或衍生作品以相同许可发布。后续操作仍核对当前版本。 |
| 注册机制 | 未参赛页面明确显示 `requires approval`；接受条款并点击 `Register` 后，网站通知主办方，申请须经主办方批准或拒绝。 |
| 审批状态 | 实际观察到已获准、`Registration Status: Pending` 和 `Registration Status: Denied`。Pending 不代表提交权限，Denied 明确表示申请被拒；不能从历史申请快照推断当前状态。 |
| 阶段与额度 | 获准后的提交页为 `Testing Phase`，结束时间 `Never`；本次页面每日额度为 `0 out of 1` / `1 out of 1`，总额度为 `∞`。这些是本次快照，逐账号重新读取。 |
| 实际 test 包 | 本次已验收输入为 7 个源视频、5919 帧；提交 ZIP 为21个根目录TXT：MOT17-01、03、06、07、08、12、14各DPM/FRCNN/SDP三组。帧数来自上游覆盖证据，不是官网返回字段；三检测命名副本在本次包内相同，以当次清单为准。 |
| 评分来源 | `My Submissions` 对应准确文件名和编号的 `Finished` 行，`Score` 列为 HOTA，显示一位小数。此路径不需要 LOGS 的 `Scores:` / `Scoring complete`。 |
| 下载与详情 | 本次首尾提交的详情均只见 DOWNLOADS / FACT SHEET ANSWERS，`Output from scoring step` 为 `file-download disabled`、无 href；新开的详情页报告 iframe 为空。不可据此称已取得评分 ZIP，其他提交/未来页面仍需按实际控件判断。 |
| 指标可得性 | 本次仅取得页面 HOTA；DetA、AssA、MOTA、IDF1、IDSW、Frag及未舍入HOTA均未知。保留空白，不从同分或其他来源补造。 |

用户已明确要求 MOT17 已核同内容条款“直接接受并注册”。在当前已授权任务和账号范围内沿用这一偏好；当前浏览器工具要求动作时确认则仍须遵守，实质变化另行核对。此偏好不扩大账号范围，也不授权新建或激活站点账号。

## 注册与续跑

1. 按 `SKILL.md` 的账号文件位置规则，默认从当前待评估项目根目录的账号文件解析账号范围；用户明确指定其他文件或分组时按其指令处理。用户指定空行之后的分组时按该组定位，不默认取整个文件开头的账号；登录后读取实际用户名，不能从邮箱前缀推断。
2. 打开上述比赛的 My Submissions，等待数据加载。若 Pending，记录待主办方审批；若 Denied，记录参赛申请被拒，均不反复注册或尝试上传。已授权按文件顺序使用其他账号时，记录不可提交账号后继续下一账号；没有该授权则保留具体阻塞。若未参赛，核对 Terms 后在用户授权与工具规则范围内接受并点击 Register。
3. 注册后读取最终响应；出现 Pending 才记录申请已受理，不能以点击按钮或勾选条款代替成功证据。分别记录每个账号的实际状态，不从一个账号推断其他账号。
4. 后续恢复先登录对应账号并重新读取参赛状态。仍 Pending 时报告具体阻塞；获准后再核对当前阶段、split、提交控件、额度及结果来源。主办方审批不由本 skill 控制。

## 上传格式与必填元数据

2026-11-26 可见 Get Started → Submission Policy 明确：评估服务器不得用于训练；不同参数设置应在训练集比较，测试服务器只提交一个结果；再次提交需等待 24 小时。

该页要求单个 ZIP，轨迹 TXT 平铺于根目录，文件名与序列名完全一致且区分大小写；每行必须为 10 列：`frame,id,bb_left,bb_top,bb_width,bb_height,conf,x,y,z`。帧号、目标 ID 和框坐标为 1-based；2D 挑战忽略世界坐标，可填 `-1`。页面 Archive structure 示例列出 MOT17-01 至 MOT17-14 的 DPM、FRCNN、SDP 三组，共 42 个文件名；这是官网通用示例，不等于已核验当前阶段实际要求的 test 成员清单。

上传前按上游缓存/模型与后处理证据填写：

- `Method name`、`Speed in Hertz` 是本次页面必填，Paper Name、Venue 可空。方法名与候选 ID 的映射保存在任务账本；不同包不能因方法名不同而失去 ZIP 身份绑定。
- 使用另行运行的 YOLOX 等检测器（即使权重公开）属于 `Private Detections`，不因 ZIP 使用 FRCNN/DPM/SDP 文件名而选 Public Detections；使用比赛提供的检测才选 Public。
- DTI 等使用后续帧的后处理应选 `Offline Tracker`，不能沿用默认 Online。纯在线结果按真实算法属性填写。
- 按 `SKILL.md` 的用户强制偏好，方法名随机生成，`Speed in Hertz` 随机填写 1–79 的整数，不再询问速度值。每次新提交保存具体所填值及 `source=user_requested_random_metadata_not_measured_FPS`；同一上传的中断恢复沿用已保存值。随机速度与官网 HOTA 分开，不能作为实测速度；不把缓存重放耗时称作完整流程 FPS。用户后续明确指定字段值时遵循最新指令。元数据中不要写凭据。
- 页面文件选择后会直接上传并创建提交；先监听 filechooser，隐藏 input 不可点击时使用实际可见回形针按钮。传输100%仍不能代替准确文件名与提交编号。

## 页面 HOTA 取分与保存

1. 定位本次准确 ZIP 文件名与 submission ID，确认实际用户名及 `Testing Phase`。保存网站日期/时区，不沿用上一账号身份。
2. 等待 `Finished` 和非空的 HOTA 数字。已观察到 Finished 先出现但 Score 暂空，刷新对应提交表继续等；不把空白写0、不重传。
3. 保存该行原始可见文本和结构化字段：编号、完整文件名、日期时间、Finished、HOTA原字符串。只保存对应行，避免包含隐藏字段或私有下载URL的整页内容。
4. 可用下载控件存在时按真实文件取分；控件禁用或详情空白时记录这一限制，保留页面HOTA即可，不反复等待不存在的下载，不造日志。
5. 取分后关闭本次新开的对应详情页，评估进行中继续使用主提交页。增量回填 HOTA 与提交编号，其余指标留空；评估结束先确认记录与证据已落盘，再按通用收尾规则关闭内置 `iab` 的全部页面。已取得 HOTA 时明确报告“已完成官网评测并取得HOTA，其余指标未取得”。同一展示HOTA仅表示展示精度下持平。

通用本地账本已支持 `page_scores.parser=mot17_hota_row_v1`，对应 capture 契约见 [ledger-format.md](ledger-format.md#2b-mot17-页面-hota-的-finished-捕获)。manifest 使用 `benchmark=MOT17`、`split=test`、`phase=Testing Phase`、`metrics=["HOTA"]`、无额外择优项；21是本次提交文件成员数，不能用该数量声称21个独立视频。已有项目表可继续使用，不强制迁移旧账本。

页面证据只证明该账号下对应行的展示分数；本地 ZIP SHA 和上游帧覆盖独立验证，不能声称服务器评分包字节已独立核验。实际可下载评分文件的格式仍未知，不套用 SportsMOT `scores.txt` 解析器。
