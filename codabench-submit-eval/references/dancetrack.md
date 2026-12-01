# DanceTrack 结果提交口径

以下入口和格式于 2026-11-26 的真实工作流中验证过，使用时仍核对比赛标题和当前阶段：

- 比赛：https://www.codabench.org/competitions/14885/
- 提交页：https://www.codabench.org/competitions/14885/#/participate-tab
- 标题：DanceTrack - Multi-Object Tracking；组织者：noahcao；阶段：Test Phase。
- test：35 个序列；已核对数据版本包含 38,551 帧。以用户当次序列清单为准，不能要求轨迹 TXT 每一帧都有目标行。
- 提交 ZIP 通常平铺 35 个 `dancetrackXXXX.txt`，不能上传“内含很多候选 ZIP”的外层合集。
- MOT 行为 10 列：frame,id,x,y,w,h,score,-1,-1,-1；沿用上游已经验收的坐标与分数格式。这个 skill 不修改跟踪输出，不增加裁框、过滤、插值或重新编号。
- 核查整数帧/ID、正框尺寸、有限数值、同帧同 ID 无重复；需要额外格式校验时用项目已有脚本。空检测帧可没有输出，但上游运行应有完整帧覆盖证据。

## 指标

官网最终分数位于 **My Submissions → 对应行的眼睛详情 → LOGS → Scoring output**，典型内容：

```text
BENCHMARK            : DanceTrack
SPLIT_TO_EVAL        : test
Evaluating 1 tracker(s) on 35 sequence(s) ...
...
Scores: {'HOTA': 68.3, 'DetA': 82.0, 'AssA': 57.0, 'MOTA': 91.8, 'IDF1': 72.3}
Scoring complete. Results written to scores.json
```

Scores 示例仅说明格式，不是预期分数。HOTA 通常作为主指标；同时保留 DetA、AssA、MOTA、IDF1。Scores 展示一位小数，COMBINED 通常有更多小数，二者分开保存。不要通过 COMBINED 反推并覆盖 Scores，尤其在舍入边界附近。

多个候选展示 HOTA 相同时报告并列；如采用 IDF1、AssA 等择优规则须说明，不能把择优顺序说成独有最高 HOTA。在线输出与 DTI 等离线后处理分开比较，不把同分的不同包互相替代。

页面曾显示每日 3 次、总计 100 次，但不要永久假设所有账号、阶段、比赛相同；读取当前实际额度与 Terms。网站 Terms 曾包含非商业研究、自有方法、禁止测试集真值及参赛者每日最多 3 次要求。

用户已明确要求 DanceTrack 已核同内容条款“直接同意”。在当前已授权任务与账号范围内直接接受并加入，不因换到另一个获准使用的已有账号就重复询问；用户限定仅已参赛账号时遵守该限制。实质变化另行核对，当前浏览器工具的现场确认硬要求仍优先；这不授权创建或激活新账号。

参数搜索、缓存重放、生成提交包和论文结论不在此 skill 范围内。历史 test 反馈是否参与选参由上游实验记录如实保留，不把本 skill 自动化取得的成绩称作未经选参的独立泛化结果。
