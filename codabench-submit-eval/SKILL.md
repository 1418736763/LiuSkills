---
name: codabench-submit-eval
description: 使用浏览器直接提交 Codabench 测试包并返回成绩，支持 DanceTrack、SportsMOT、MOT17 和 MOT20。
---

# Codabench 提交评估

当前 Agent 直接执行，不调用子 Agent。收到测试包和评估账号后立即开始。不搜索项目或历史成绩，不解包校验、不跨任务去重、不建账或归档。仅要求说明或修改本 skill 时不提交。

## 强制页面白名单

默认拒绝。以下规则优先于比赛参考、提交、切号、重试、取分和继续其余项。仅允许 [scripts/allowlist.mjs](scripts/allowlist.mjs) 中的 8 个完整地址。必须使用 [scripts/guard.mjs](scripts/guard.mjs) 拦截主页面导航，模块内部调用 allowlist 二次校验。禁止自行扩展或绕过。

| 键 | 唯一许可用途 |
|---|---|
| home | 仅登录或退出后自动落地。只检查地址，禁止主动打开、刷新、读取首页或点击首页链接。直接前往获准的下一页。 |
| login | 打开登录页和提交登录表单。 |
| logout | 仅通过账号菜单的 Logout 向该地址 POST，禁止直接打开。 |
| profile | 仅核对当前账号，允许使用账号菜单退出。 |
| DanceTrack、SportsMOT、MOT17、MOT20 | 仅当前任务对应比赛的提交页，可上传、查询、读取页内评分及通过原生控件下载评分文件。 |

1. 每个会话从专用空白页开始，由执行器先调用 `const g = await protect(page, 比赛键)`。整个受保护流程必须在同一轮脚本、同一标签页内完成。用 try/finally 在脚本结束前关闭该专用页，禁止留下无人监控的页面。不得接管用户已有页面。若需人工操作，先结束自动化，恢复时从新空白页重新初始化。
2. 仅用 `await g.go(用途键)` 打开 login、profile 或当前比赛页，禁止直接 goto、刷新、前进后退、点击导航链接或打开新窗口。登录与退出只用 `await g.auth('login' 或 'logout', 唯一的按钮或退出链接 CSS 选择器)`。只允许该 POST 直接重定向至首页，返回 redirect-only 后直接用 g.go 离开。逐字符匹配完整地址，禁止省略片段或追加参数。禁止访问或读取任何比赛的 `#/pages-tab` 及其变体。
3. 所有页内读写都用 `await g.step(当前用途键, () => page.snapshot())` 的形式包裹，每次只执行一个非导航动作。使用稳定选择器，避免依赖 CDP 调用后失效的快照编号。等待用 `await g.wait(毫秒数)` 处理暂停请求和路由变化。禁止并行操作或长时间阻塞事件处理。
4. 页面自身加载资源、调用接口和原生上传下载可正常进行。禁止主动打开、读取或直接请求名单外的地址，包括嵌入页、下载链接和 API。禁止借脚本、其他工具、新标签或历史导航绕过检查。下载若变为页面导航，同样受限。
5. 目标不明、初始化失败、拦截器异常或意外跳转时，立即停止整个任务，关闭专用页，不读内容、不重试、不降级。简报受阻原因并等待用户决定。仅在用户明确修改白名单后才可放行新增地址。

## 浏览器选择

不限定浏览器品牌或自动化工具。优先使用用户指定的兼容浏览器，未指定时任选可用的兼容环境。每个会话都必须支持现有 guard 的 CDP 请求拦截和事件监控。缺少必要能力或保护初始化失败时停止，禁止改用无拦截的操作方式。

- 已有兼容页面时，使用原有 `withPage(fn)` 创建新空白页、执行 `await fn(page)`，在 `finally` 中关闭该页。
- 使用 Playwright 管理 Chrome、Edge 或其他兼容的 Chromium 浏览器时，从 [browser.mjs](scripts/browser.mjs) 导入 `withBrowserContext`，给执行器传入 `withPage: withBrowserContext(context)`。由调用方提供获授权的浏览器上下文，适配器只创建和关闭本次专用页。
- 其他工具可用 `withPage` 适配。页面需提供 `url`、`cdp`、`events`、`evaluate`、`snapshot`、`click`、`fill` 和 `setInputFiles`。按 [browser.mjs](scripts/browser.mjs) 的事件列表依序交付并清空已读事件，禁止丢弃重定向或路由变化。由 guard 独占导航放行决策。

## 固定执行入口

在 Node.js 中导入 [runner.mjs](scripts/runner.mjs) 的 `run`，通过 `withPage` 接入所选浏览器，不得另写上传流程。每次新任务生成一次 crypto.randomUUID() 作为 token，保留到全部结束。首次传 resume=false，恢复、换号、取分传同一 token 和 resume=true。禁止因错误改用新 token。重建会话时重新启用 guard。

传入 competition、phase、files（绝对路径数组）、accountFile、metadata(job)（返回 method 和 speed）、withPage(fn)、report（脱敏进度）。仅明确指定次数时传 rounds。select(list) 仅筛选本次获授权且符合赛事规则的账号，按原顺序。仅在允许切号时继续 unavailable，已拒绝或不可用的账号本任务内跳过。DanceTrack 提供 markFull(key) 按参考写回，DanceTrack 和 SportsMOT 提供 readScore({g,p,key,row,job})，仅用 g.step 按参考提取全部指标，未齐返回 null。MOT17/20 内置取分。

[submit.mjs](scripts/submit.mjs) 按真实路径和轮次去重，上传前写入临时状态。未确认、崩溃或网络中断只能恢复查询。锁冲突先确认旧进程已结束，仅解除失效锁，不删任务状态。任务完成清理。[account.mjs](scripts/account.mjs) 核对身份和资格。[monitor.mjs](scripts/monitor.mjs) 按编号合并重复行。complete=false 时保留状态继续跟踪，不能把未出分当成成功。

[recovery.mjs](scripts/recovery.mjs) 仅对已分类的普通超时按 2、5、10 秒重建受保护会话，先核对身份、额度和原记录。重试耗尽保留状态并报告。拦截异常仍按上方规则立即停止。不得通用重试上传。

## 提交流程

1. 根据任务或包名确定比赛，读取对应比赛参考。无法确定时只询问缺失信息。
2. 从指定账号或分组首位按顺序选择可用账号，身份一致时复用登录。进入提交页，额度不足或账号不可用时依次切换。
3. 按用户指定值或比赛说明填写必填项。仅对本次清单防重。同一文件默认只提交一次，即使重复列出或切换账号也不再提交。仅用户明确要求重复时按指定次数执行。不同文件不因同名合并。
4. 上传前仅记下当前包已有的同名编号，历史提交不影响本次上传。触发上传即标记该包本轮已尝试，按新增编号确认接收，同一编号重复显示只算一次。接收不明时只回原账号核对，禁止重传。在当前会话中关联文件、轮次、账号和编号。网站允许时立即上传下一项，无需等上一项评分。
5. 按原账号和编号持续跟踪。临时错误自动恢复，排队时继续等待。显示 `Finished` 后读取对应成绩，分数尚未显示时继续取分。终态失败或确实受阻时记录简短原因，继续其余项。

比赛参考 · [DanceTrack](references/dancetrack.md) · [SportsMOT](references/sportsmot.md) · [MOT17 / MOT20](references/mot17.md)

开始和阶段变化时简报进度，持续等待或工作时每 60 秒内更新一次。最终按包或轮次仅返回标识、状态和实际评分，未完成附简短原因。不得展示账号、凭据、提交编号、路径或日志。
