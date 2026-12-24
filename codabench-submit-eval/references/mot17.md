# MOT17 / MOT20 共用提交与取分

直接打开下表中目标比赛的 My Submissions。评估可按任务需要访问登录、详情、报告等页面，禁止访问任意比赛的 `#/pages-tab` 及其子路由和参数变体。Terms / Get Started 按实际目标 URL 判断，不按标签名称一概禁止。通用提交、续跑和归档见 [SKILL.md](../SKILL.md)，这里只列差异。

| 数据集与入口 | test 的 ZIP 根目录成员 | 页面解析器 |
|---|---|---|
| [MOT17 · 10049](https://www.codabench.org/competitions/10049/#/participate-tab) | `MOT17-{01,03,06,07,08,12,14}-{DPM,FRCNN,SDP}.txt`，7 个视频共 21 个文件 | `mot17_hota_row_v1` |
| [MOT20 · 10050](https://www.codabench.org/competitions/10050/#/participate-tab) | `MOT20-04.txt`、`MOT20-06.txt`、`MOT20-07.txt`、`MOT20-08.txt`，不加检测器后缀 | `mot20_hota_row_v1` |

- **包结构。** 以上只列 test 部分。按当前比赛要求和交付清单核对是否还含 train，`expected_members` 填完整清单。TXT 文件名区分大小写，每行 10 列 `frame,id,bb_left,bb_top,bb_width,bb_height,conf,x,y,z`。帧号、目标 ID 和框坐标从 1 开始，2D 的末三列可填 `-1`。
- **参赛。** My Submissions 显示当前参赛状态和申请入口，可记录 Approved、Pending、Denied 等返回状态。
- **取分。** 确认 `Testing Phase`、`test` 和 Score 列含义为 HOTA。按编号和完整 ZIP 名定位 `Finished` 行，分数空白时刷新该表。保存原行和一位小数 HOTA，按[页面证据格式](ledger-format.md#2b-mot17--mot20-页面-hota-的-finished-捕获)记录。HOTA 可直接从提交行取得；其他实际格式见[扩展参考](adding-dataset.md)。

MOT17 于 2026-11-26 通过官网核验。MOT20 的编号和 test 清单为历史项目验收记录，页面取分经过离线样例测试；使用时以本轮输入清单及当前比赛要求复核，不依赖原项目脚本或目录。当前比赛标题、阶段、参赛状态、额度和规则从实际页面核查；只能通过 `pages-tab` 确认的字段保持未核状态，必要时记录阻塞。

## 表单填写

按用户最新偏好，MOT17 / MOT20 仅填写必要的两个字段：

- `Method name`：当前候选的实际方法名称，从其配置或交付说明读取；不能沿用其他候选名或生成随机名称。
- `Speed in Hertz`：20–40（含端点）之间的随机整数，用于本次表单测试，非实测速率。预先保存并在续跑时复用，记录 `source=user_requested_random_metadata_not_measured_FPS`。

Paper Name、Venue、Detections、Tracker Type 等可选字段不填写、不修改。保留页面默认值并在本地保存实际观察到的表单快照；本地实际检测来源及在线/离线属性另存，不能把默认值当作方法事实。若网站新增其他必填项，保存实际校验信息后再处理缺项，不自行编造字段。
