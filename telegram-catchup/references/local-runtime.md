# 本机运行配置

`profile.json` 指向已验证的本地运行器：

`C:/Users/86153/Documents/Codex/2026-12-01/telegram/work/tdl/run_tdl.py`

运行器调用官方 tdl 0.20.4 Windows 64 位便携版。会话、代理配置、日志和原始导出留在项目 `work/tdl/`，不打包进 skill。跨聊天使用同一 profile；路径缺失时报告具体路径，不擅自重建或切换账号。

先尝试使用现有会话读取，有效就直接沿用。明确未登录或会话失效时，主动打开现有扫码登录入口，不另建 tdl 或更换 namespace。配置 `login_launcher_path` 的默认值是项目 `outputs/tdl-扫码登录.cmd`。这是用户需要看到并输入的登录窗口，可以按如下方式启动：

```powershell
Start-Process -FilePath "C:/Users/86153/Documents/Codex/2026-12-01/telegram/outputs/tdl-扫码登录.cmd" -WorkingDirectory "C:/Users/86153/Documents/Codex/2026-12-01/telegram" -WindowStyle Normal
```

通知用户在手机 Telegram 的设备管理中扫码，启用两步验证时在本地窗口输入密码。密码和验证码不进入聊天。不要同时启动多个登录窗口；用户完成后重新读取验证。仅退出码 0 不足以证明登录成功。网络、代理或限流问题不触发重新登录。

默认清单为 `C:/Users/86153/Desktop/TG群聊清单.txt`，以用户对桌面文件的修改为准。最终摘要直接显示在聊天中，不保存报告文件；JSON 和消息 Markdown 仅作本机中间数据。

只读调用由脚本封装：

```text
tdl chat ls -o json
tdl chat export -c USERNAME_OR_RAW_ID -T time -i START_UNIX,END_UNIX --all --with-content --raw -o FILE
```

时间端点按秒闭区间；列表的数字 ID 是原始正数，不加 `-100`。指定群或频道必须在账号当前可访问列表中。列表、权限或读取失败如实报告；顺序读取，遇限流等待或报告，不通过并发或换账号规避。

本 skill 为时间范围全量读取，不使用旧增量状态、会话代次或历史摘要导入。
