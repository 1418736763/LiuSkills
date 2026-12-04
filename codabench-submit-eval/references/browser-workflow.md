# 内置浏览器的提交与取分

使用当次工具文档支持的 API。以下是本工作流的已验证形态，不是永久固定的选择器；先读取当前页面状态，再决定定位方式。

## 页面和账号

- 固定一个主比赛标签页。辅助函数显式接收 `tab`，不要捕获之后被重新赋值的旧标签页变量；此前旧闭包曾让新账号操作落到旧页面。
- 启动先列出当前 `iab` 标签页；不存在才新建。失效标签页在同一浏览器中重新获取，不切换到别的浏览器来处理错误。
- 登录以刷新后页头的实际用户名为准；邮箱前缀不一定等于用户名。退出后确认看到 Login，再进入正常登录表单，填写用户授权的既有凭据。不要保存密码或输出密码字段内容。
- 点击 Log In 后先等导航和页头身份稳定，再进入比赛。导航/定位超时不等于登录失败；已到主页且出现真实用户名时继续，不再次递增账号序号或重复登录。`Pending`、`Denied`、已获准及额度耗尽分别记录，不从一个账号推断其他账号。
- 重复流程使用一个显式状态对象，随函数参数传入 tab、候选、账号序号和元数据；一次切换只推进一个账号序号。避免重声明顶层变量后旧闭包仍引用旧候选；上传前核对实际候选 ID、文件路径与当前用户名。
- 从公开列表的 Search 框输入数据集名称，按 Enter 应用搜索。`Any (OR)` 是筛选模式，点击后未必立即应用搜索。比赛链接可能新开标签页，导航后查实际标签页再继续。
- 比赛的 **My Submissions** 初始加载可能先显示空表或 None；等当前账号的参赛状态/额度出现。需要注册时先查看 Terms，按当前用户范围和工具确认规则处理，不用新账号注册 skill 代替比赛注册。

## 上传：一次动作可能立即消耗额度

调用前阅读浏览器的 `file-uploads` 文档。先监听文件选择器，再点击实际上传 input 或其可见关联控件：

```javascript
async function uploadKnownFile(tab, uploadControl, absoluteZipPath) {
  const pending = tab.playwright.waitForEvent('filechooser', { timeout: 10000 });
  await uploadControl.click();
  const chooser = await pending;
  await chooser.setFiles([absoluteZipPath]);
  return await tab.getAXState({ emit: false, disableDiffing: true });
}
```

看到 `Running <filename> (ID = ...)` 就已接收，即使列表仍显示 `Loading Submissions...`。其他常见状态为 `Submitting`、`Submitted`、`Running`、`Finished`。初始日期可能是 `Invalid DateTime`；等真实时间加载，不把它写成评测日期。

若实际文件 input 隐藏，正常点击无可见匹配时，改用本次页面已观察到的可见回形针按钮/关联控件，并重新监听 filechooser。选择文件前可保存不含凭据的上传意图（候选、ZIP SHA、实际用户名、账号位置、元数据）；意图不是已接收证据。0–100% 只是传输进度，等准确文件名对应的新提交行和编号出现再记接收。等待新行超时后继续对账，绝不直接再次 setFiles。

若第一次观察只看到旧编号，继续读取当前状态或按准确文件名查行；不要盲目重传。`Could not verify your ability to make a submission` 需要核对身份、额度和是否已有编号，不能据旧额度数字推断创建成功。

最多同时保持当前网站允许的提交数。一次账号会话内处理并取完分，避免跨多个共享会话标签页切换账号后失去结果访问。

## 按数据集选择结果来源

从当前数据集参考和实际详情 UI 选择结果来源，不把 LOGS 当成所有比赛的必经入口：

- `ui_logs`：读取评分输出日志；DanceTrack 已验证采用下述 LOGS 流程。
- `downloaded_artifact`：通过对应提交详情的可见下载控件取得结果文件；本轮 SportsMOT 用户明确要求该路径。按当前工具下载文档取得真实落盘文件，再用本地文件工具检查原文件、容器成员和评分字段。未知格式先检查，不能猜文件名或包装类型，也不能用终端 HTTP/隐藏 API 补下载。
- `page_scores`：直接读取对应提交的页面评分字段，保留实际字段名、显示精度和身份绑定。

下载或读取前，先根据准确文件名与 submission ID 核对当前详情归属。下载记录绑定该 UI 动作、submission ID、账号和原提交包 SHA，并保留原下载文件及 SHA；如果下载内容不含编号，说明编号来自 UI 绑定。私有签名下载地址不写入公开说明或技能参考。

完成证据按实际来源核对：网站 Finished 与评分文件/页面的有效结果可以组成完成证据，不要求为下载或页面模式补造 `Scores:`、`Scoring complete`。先核对本地账本工具当前实现支持的来源，不向日志专用解析器传造出的日志。

`Finished` 可能先于分数字段出现。分数暂空时保留编号并刷新提交表，既不填 0 也不重传。下载前检查控件可用状态：MOT17 已观察 `file-download disabled` 且无 href，此时不要反复等待 download；记录不可用，按提交行保存实际 HOTA。不能从其他账号/提交的详情推断当前包的其他指标。

## LOGS 取分和身份绑定（已验证 DanceTrack）

1. 根据完整文件名与预期 submission ID 定位行，确认 Finished。
2. 记录该行详情链接的 `href` 和本次点击前标签页 ID 集合，再打开详情。
3. 主提交页仍可能不导航，而是显示 DOWNLOADS / LOGS / VISUALIZATION 弹窗。优先在这个弹窗点击 LOGS。
4. `No logs available for this submission` 有时只是详情异步加载的短暂状态；等 Scoring output 出现，再读取完整日志。普通语义定位若失败，先读状态/截图排除过渡动画，再用新观察支持的 AX 或坐标定位。
5. 确认本日志完成、比赛/阶段正确，读取最终 `Scores: {...}`。立即把 raw_log 与对应文件名、submission ID、用户名、网站时间绑定到本地捕获记录。
6. Escape 关闭弹窗，等其隐藏，再打开下一份详情。不要连续点击不同提交的眼睛按钮而未核对当前弹窗归属。

日志模式只复制 Scoring output 文本。不要把包含私有签名下载链接的整页 AX 树作为评分日志公开保存。

## 额外空白页清理

已验证的详情链接存在 `target="_blank"`；同一点击还可能打开主页面内的详情弹窗。新标签页常仅显示空的嵌入报告，LOGS 可从主页面读取。不要试图用只读 DOM evaluate 修改 `target` 或覆盖 `window.open`。

评估进行中，在浏览器会话里保存本次点击前的标签页 ID；读完日志后，只关闭本次新增且 URL 对应本次已观察详情链接的页面。此时保留主提交页和原有页面，评估结束后按下节统一关闭全部页面。

```javascript
// beforeTabs 来自打开这份详情前的 cua.listTabs({browser:'iab', emit:false})。
// detailUrl 来自刚才该提交行的 href，使用当前 tab URL 解析为绝对 URL。
async function closeNewDetailTabs(mainTab, beforeTabs, detailUrl) {
  const beforeIds = new Set(beforeTabs.map(t => t.id));
  const expected = new URL(detailUrl);
  expected.hash = '';
  const current = await cua.listTabs({ browser: 'iab', emit: false });
  let closed = 0;
  for (const info of current) {
    if (info.id === mainTab.id || beforeIds.has(info.id) || !info.url) continue;
    const actual = new URL(info.url);
    if (actual.origin !== expected.origin ||
        actual.pathname.replace(/\/$/, '') !== expected.pathname.replace(/\/$/, '')) continue;
    const extra = await cua.getTab(info.id, { browser: 'iab' });
    await extra.close();
    closed++;
  }
  return closed;
}
```

在同一个结果处理段中执行捕获、清理和状态保存。失败也先保存已知 submission ID；不要为“验证关闭行为”再创建一个真实评估任务。

中断或 REPL 状态丢失后，从磁盘记录恢复当前候选、已接收编号、账号位置和元数据，再观察真实页头/提交行；只上传尚未接收的候选。旧阻塞说明可保留历史快照，但最新状态应明确指向续跑账本，不能被旧记录覆盖。评估进行中的工具切换和等待按当前浏览器文档完成页面标记及 browser-complete；凭据只留本次临时内存，结束后清除引用。

## 评估结束后的留档与关闭

1. 先完成本地回填与留档，确认记录文件和原始证据可读取。记录比赛/阶段、候选与 ZIP SHA、实际用户名、submission ID、网站时间/时区、最终状态、实际取得的指标及其来源、元数据映射；未完成项另记阻塞原因、已知编号和比赛提交页入口，供后续重新打开并对账。只保存普通比赛入口，不保存凭据、cookie 或私有签名链接。
2. 全部候选评估完成，或已记录阻塞并结束本轮时，通过当前工具文档支持的方式列举并逐一关闭用于评估的内置 `iab` 浏览器内所有标签页，包括主提交页、结果详情页、空白页和开始前已有页面。关闭前完成下载和证据落盘；仍在等待评测或人工接管时不执行最终清理。
3. 关闭后重新列举标签页，确认无剩余页面；若某页关闭失败，将失败情况写入本次记录并在最终回复说明。按工具规则输出 browser-complete，最终交付本地记录链接、已评/待评数量及关闭结果。
