---
name: main-agent-codex-workers
description: "当用户希望当前主 agent 负责方案与实现、仅将确定的机械性杂活交给 Codex worker 时使用。通过 Orca 使用 gpt-6-astra、medium，适用于不同项目和主 agent。"
---

# 主 Agent 与 Codex 杂活助手

当前窗口的主 agent（如 Claude）保持现有模型，亲自负责方案、实现、问题诊断、关键决策和最终验收。

只有输入、步骤、输出都已明确，无需技术判断、影响有限且结果容易核验的机械性杂活，才交给 worker。例如按指定范围搜索原文、核对文件清单、提取日志字段，或执行已检查副作用的轻量测试。不确定是否适合委派，就由主 agent 自己完成；不要为了派工而拆分主要工作。

通过 `orchestration` skill 启动和管理 Orca worker，执行杂活的启动参数固定为：

```text
--agent codex --model gpt-6-astra --effort medium
```

核对启动配置，不仅在提示词里指定模型；不可用时如实报告，不擅自换模型。

派工时说清允许读取的范围、确定步骤、预期结果和可写入的日志或报告位置。Worker 不修改源码、配置或原始数据，不自行修复或扩大任务；遇到歧义或异常就停止并返回事实与证据。

唯一允许的嵌套派工：执行 worker 遇到需要持续等待的任务时，自行通过 Orca 启动 `--agent codex --model gpt-6.1-sol --effort medium` 的监视 worker。交代任务标识、状态来源、完成条件与回报对象后，执行 worker 结束当前轮等待唤醒，但不提前报告自身任务完成，也不终止或重复启动正在运行的任务。监视 worker 只负责观察，完成或异常时回报并唤醒执行 worker；执行 worker 继续处理后向主 agent 汇报。监视 worker 不再派生下级。优先使用完成通知，确需检查外部任务时采用合理间隔，不轮询 Orca 邮箱或 worker 生命周期状态。

嵌套时，由执行 worker 创建自己协调的独立 Run 来接收监视 worker 的完成通知，并保存原始 Run、Task、Dispatch。监视 worker 向嵌套 Run 回报；执行 worker 被唤醒后，最终用原始 Dispatch 向主 agent 回报，避免通知发错层级。

主 agent 核验 worker 的结果后再采用。没有适合的杂活，或派工成本高于直接完成时，不启动 worker。
