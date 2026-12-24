# codabench-submit-eval

通过内置浏览器提交 Codabench 结果 ZIP、跟踪评测、自动切换账号、重复提交、归档指标和断点续跑。流程见 [SKILL.md](SKILL.md)。

## 调用

调用 $codabench-submit-eval，主 Agent 只提供待评估测试包的绝对路径或包清单。执行子 Agent 自行定位比赛、账号、清单和输出目录，并使用当前环境的内置浏览器工具独立完成评估。

主 Agent 交付测试包后仅等待并转述最终评估结果，不索取进展或执行细节，不干预评估。子 Agent 使用自然语言 `commentary` 直接向用户说明阶段变化，持续工作或等待时不超过 60 秒更新一次；不以命令输出代替说明，不再次委派、不等待主 Agent 审批。最终答复仅返回每个测试包的标识、完成状态和已验证评分，未完成时仅附简短原因；具体账号、提交编号、证据、账本和续跑信息内部归档。详见[用户可见进度](SKILL.md#子-agent-的用户可见进度)。维护和开发验证仅适用于用户另行明确要求的独立维护任务，不与评估混做。

DanceTrack 首次登录填写凭据前就须读取 `评估账号.txt`、排除已满账号并选定本次账号，不能先登录文件第一条或浏览器自动填充的账号再筛选；后续新增提交、切号和重新登录也须重读筛选。任何评估阶段确认总额度已满，都须在该文件中标记对应账号并回读验证，包括最后一次上传后、仅取分及收尾，不以需要再次切号为前提。每日额度用尽不写成总额度已满；只有本轮实际待处理旧编号明确绑定原账号时，才允许为对账和取分登录已满账号。详见[首次登录顺序](references/dancetrack.md#首次登录与选账号顺序)和[额度标记规则](references/dancetrack.md#账号额度筛选与标记)。

评估期间禁止访问任意比赛的 `https://www.codabench.org/competitions/<id>/#/pages-tab`，包括其子路由和参数变体。`#/participate-tab` 是提交入口；登录、退出、切号、搜索、详情、报告、日志和下载可按任务需要正常导航，但不得进入 `pages-tab`。Get Started / Terms 是否可访问按实际目标 URL 判断；必要步骤只能通过禁页完成时，子 Agent 内部保存断点和实际阻塞，最终仅返回相关包的未完成状态及简短原因。MOT17 比赛编号为 `10049`，MOT20 为 `10050`，DanceTrack 为 `14885`，SportsMOT 为 `13077`。

默认提交成员内容不同的真实结果包，改名或重新压缩同一内容不算不同包。只有用户本轮明确要求同包重复测试，才启用 `repeat_test`；“连续提交 N 次”不会自动启用，历史测试设置也不会作为新调用的默认值。唯一内容不足时，将缺口作为相关测试包未完成的简短原因返回，不在执行途中索要补包或追加重复授权。

| 数据集 | 评分来源 |
|---|---|
| DanceTrack | LOGS → Scoring output |
| SportsMOT | 下载评分 ZIP 中的 scores.txt |
| MOT17 / MOT20 | 对应提交行的一位小数 HOTA |

其他来源配置见 [添加数据集](references/adding-dataset.md)。账号、额度、提交编号及评分证据保存在本次任务目录。

## 本地账本

本节命令、配置、命令行输出及生成文件均供执行子 Agent 内部使用，不要求主 Agent 准备或读取，也不作为子 Agent 的回传内容。

Python 3.10 或更新版本，使用标准库：

下列 `<skill-root>` 表示当前实际 `SKILL.md` 所在目录，其他尖括号内容替换为本轮实际路径；均不是固定目录。使用完整路径调用，不要求在 skill 目录运行。

```text
python "<skill-root>/scripts/evaluation_ledger.py" prepare --manifest "<manifest-path>" --state-dir "<state-dir>"
python "<skill-root>/scripts/evaluation_ledger.py" begin-upload --state-dir "<state-dir>" --capture "<upload-intent-path>"
python "<skill-root>/scripts/evaluation_ledger.py" record --state-dir "<state-dir>" --capture "<capture-path>"
python "<skill-root>/scripts/evaluation_ledger.py" export --state-dir "<state-dir>"
```

字段和示例见 [ledger-format.md](references/ledger-format.md)。脚本核验 ZIP CRC、成员、SHA256、提交身份及评分证据，导出 evaluation.csv 与 summary.json。默认 `begin-upload` 拒绝已使用或候选清单中的重复内容；`record` 仍保存网站已经发生的真实编号及补录证据。明确同包测试的配置和独立次数统计见[重复提交](references/repeat-test.md)。

`begin-upload` 成功仅表示本地预留、防重和账号字段绑定通过，不读取或写入 `评估账号.txt`，也不确认实际登录身份或网站额度。子 Agent 仍须完成 DanceTrack 的账号文件筛选、实际身份与页面额度核验，确认总额度已满时先写回标记并回读验证；全部条件满足后才调用一次浏览器上传。接收不明时用 `mark-uncertain` 保留断点并先对账。官网 Finished 缺证据仍保存编号，标记 `pending_evidence`，补齐证据后才计为已取分。

## 开发验证

以下命令仅用于独立维护任务，不属于评估流程，评估子 Agent 不执行开发测试。

```text
python -B -m unittest discover -s "<skill-root>/scripts" -p "test_*.py" -v
```

文本采用 UTF-8，单元测试使用临时样例验证本地脚本。评估结果与提交证据按任务归档。
