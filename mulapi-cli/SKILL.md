---
name: mulapi-cli
description: 在 Windows 上通过本机 MulAPI CLI 操作 MulAPI-monitor 的 GPUI 监控看板。用于巡检站点和钱包、查主站用量及未读提醒、管理分组和刷新任务、修改配置、控制窗口、备份迁移或批量操作。适用于上下文已明确指向此看板的请求。
---

# MulAPI 看板操作

## 连接与查询

在任意目录的 PowerShell 中运行。每个新 shell 需重新设置变量。脚本使用本机 Python 3 标准库。

```powershell
$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$codexDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$cli = Join-Path $codexDir 'skills\mulapi-cli\scripts\mulapi.py'
python $cli overview
```

- `overview` 是本技能的只读巡检，不带参数。汇总状态、站点、主站分组、钱包异常、迁移暂停、未读数、活动和间隔，不显示名称、地址或提醒正文。钱包异常与迁移暂停可能重叠，`review` 为去重数。分项间隔 0 表示继承 `minutes`。活动计数会累积，报告本轮结果看对应任务。
- 不带参数时查询 `status`。其他命令转交正式包的 `mulapi.exe`，默认加 `--no-start`，只阻止自动启动，已运行的实例仍可被修改。只探测时用 `python $cli status --fields version,mode,smoke,visible`。需要启动监控时将 `--allow-start` 放在首位，执行 `python $cli --allow-start app start --wait`，核对 `Running`。启动会恢复自动联网。正式操作确认 `smoke=false`，不要清除已有测试环境标记来绕过隔离。
- 演示用 `python $cli --allow-start app demo`，**后续每条命令或整批都加 `--demo`**，核对 `data.demo=true`。演示不可用时停止，不要删掉标志重试。演示无 `overview` 或 `job.*`，可用 `status --demo` 和 `refresh all --demo --wait`。只退出演示用 `app quit --demo --yes`。
- 默认路径为 `$HOME\Desktop\MulAPI-monitor\dist\gpui-main-unpacked\mulapi.exe`。遇到 `HOST_MISMATCH` 或路径变更，用 `Get-Process -Name MulAPI-GPUI | Select-Object Id,Path` 核对目标，当前 shell 设置 `$env:MULAPI_CLI_EXE` 为目标同目录下 `mulapi.exe` 的绝对路径。不要猜测其他构建包或自动切换版本。

## 按任务找命令

直接使用安装版本的 `schema`。命令名可用空格或点号，写全子命令，裸 `refresh` 会刷新全部。用 `python $cli schema --fields commands.command,commands.description` 查索引，`python $cli schema group.set` 查字段、枚举、风险、交互及返回值，`python $cli help ui.open` 查用法。这些查询无需启动看板。示例中的命令接在 `python $cli` 后。

| 目标 | 操作 |
|---|---|
| 发现异常 | `site list --attention --fields total,items.id,items.issues.attention`，`review list --filter wallet` 或 `--filter paused`。查单站用 `site show`、`wallet get`、`group get`。结合 `checkedAt`、`state`、`stale` 判断时效 |
| 查用量、历史和未读 | `main usage`、`main recent --limit 5`、`history list`、`alert list --unread --fields total`。打开提醒规则或历史窗口会标记已读 |
| 刷新与调度 | `dashboard get` 读快照，`dashboard reload` 重读本地数据。按请求选择 `refresh wallet`、`refresh site`、`refresh main` 等联网范围。定时设置用 `schedule get`、`schedule set` |
| 窗口 | `ui status` 查看页面，`schema ui.open` 返回的 `data.commands[0].args.page.pageFields` 给出各页参数。用 `ui page --number 2` 翻页。`ui open remove --site ID` 只展示确认页。`ui hide` 收至托盘，`app quit` 停止监控 |
| 其他操作 | 按需在项目 `$HOME\Desktop\MulAPI-monitor\docs` 中查 `cli-coverage.md` 的功能映射、`cli-commands.md` 的登录、分组、线路、QQ、备份、同步、更新等参数，或 `cli.md` 的多步流程。读取中文文档用 `-Encoding UTF8`。示例中的 `.\mulapi.cmd` 换成 `python $cli` |

## 写入和核实

1. 站点优先使用已核实的 ID。数字名称优先解析为编号，重名查看 `data.candidates`。列表 `offset` 从 0 起，详情 `index`、移动位置和页码从 1 起。只移动一个站点用 `site move`，`site order` 会覆盖完整顺序。
2. 先读当前值，只提交所需字段。支持 `revision` 时带上当前版本，冲突先重读。数组整体替换，单改倍率提醒开关时省略 `watches`。单站登录与分组共享版本，登录后重新取值。`login` 省略站点会作用于默认账号。分组变更来源、重新发现、应用新选择要分步完成。
3. 只在用户已授权相应操作时使用 `--yes`，`--interactive` 表示需要本机参与。退出码 5 时核实授权或交互条件。不要自行放弃草稿、发送 QQ 测试、覆盖剪贴板或提交恢复。预检生成临时票据，核对摘要后使用对应票据。恢复提交会退出看板，下次启动生效。
4. JSON 入参用 UTF-8 对象、驼峰字段，避免与命令行或 `settings` 重复。凭据只用已有安全来源在内存中经 `ConvertTo-Json -Depth 32 -Compress | python $cli … --input -` 传入。不要将密钥写入命令、日志或文件，不要把脱敏响应原样写回。按需筛选输出，不默认公开地址、账号、票据和正文。
5. 检查 `$LASTEXITCODE`、`ok`、`error.code` 和 `data`，保存后读回。若 `local=true` 且 `persistent=false`，仅当前窗口生效。`--fields` 只筛选成功回执，点分字段可能保留为单个键。`unmatchedFields` 表示字段未匹配，别因此重发写操作。
6. 异步任务用 `--wait` 或 `job wait <jobId> --timeout 90`。核对 `done`、`failed`、`cancelled`，刷新还看 `queued`、`skipped`、`paused`。超时、断连或部分失败先查 `job list` 和对应读取命令，结果不明时停止重复提交。按编号取消，裸 `refresh cancel` 会取消所有刷新。

## 批处理

`schema batch` 查看结构。下面仅查询已有实例，管道输入也适用于单条命令。

```powershell
$plan = @{ steps = @(
    @{ id='host'; command='status' }
    @{ id='alerts'; command='alert.list'; args=@{ unread=$true; limit=1 } }
) }
$reply = $plan | ConvertTo-Json -Depth 32 -Compress | python $cli batch --input - | ConvertFrom-Json
$reply.data.steps | Select-Object id,ok
```

步骤 ID 唯一且不含点。引用前面成功结果用 `@{ '$ref'='lookup.data.items.0.id' }`。高风险步骤逐项填 `confirm=$true`，外层 `--yes` 无效。默认遇错停止，退出码 8 时检查 `data.steps` 和 `data.skipped`，已执行步骤不回滚。`app.quit`、`backup.commit`、`update.switch` 只能在末步。
