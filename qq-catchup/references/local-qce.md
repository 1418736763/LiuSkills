# 本地 QCE 运行与恢复

当前完整环境为 QCE v6.4.3 Windows Shell 包，主目录：

`C:/Users/86153/Documents/Codex/2026-12-01/telegram/work/qce/`

它复用本机 QQNT 安装；没有安装或登录时不要换用旧 qq-cli 测试实例，也不要同时启动两套加载器。清单只定义后续读取目标，不授权加入群、发消息或读取私聊。

## 连接与登录

配置的 API 是 `http://127.0.0.1:40653`，bridge 是 40654。业务接口用 Bearer token，令牌文件路径见 `profile.json.security_path`。脚本在本机读取令牌，不能把值写进命令参数、聊天、manifest 或下载 URL。保持默认 token 和 IP 白名单，不扩大到远程地址。

1. 运行读取脚本的 `--status`，不要只判断端口存在。`/health` 必须显示 `mode=plugin` 和 `online=true`；standalone 只浏览已有导出，不能读取当前群。
2. 未登录但服务仍在启动时，检查原有启动记录并等待同一进程；不要重复启动或接管普通 QQ。检查到登录页/二维码后，让用户在本机扫码并完成验证。密码、验证码不进入聊天。
3. API 不存在时，先核对 `profile.json.launch_record_path` 的已记录 launcher PID 是否仍在运行（只查进程元信息）。若仍在运行，查看是否等待扫码或初始化，不能另启重复进程。确认旧进程已结束且目标端口空闲，再运行 `python profile.json.launcher_path` 指向的现有启动器。
4. 本机二维码文件由 `profile.json.login_qr_path` 定位。确认它来自当前启动且未过期后，才复制到本次聊天项目的 `outputs/` 给用户显示；二维码自动更新时，旧图片不会同步刷新。用户完成后重新检查在线状态并实际读取验证。

原启动器为 `work/qce/launch_qce.py`，设置项目内 profile、安全配置和日志。启动脚本是官方 `launcher-user.bat`，无需管理员；它会同步项目 qqnt.json，并向 QQ 安装的 `resources/app/loadNapCat.js` 放兼容入口。旧同名文件备份在 `work/qce/original-loadNapCat.js`；不要手动改 QQ package.json 或绕过安全提示。

默认 bridge 40654 发生端口冲突时，上游可能终止占用进程。因此启动前确认 API 和 bridge 两个端口空闲；若占用者不属于当前 QCE，不结束它、不直接启动。更改为明确空闲端口后，需同步启动器和相关配置。不能为普通读取故障自动停止或重启用户 QQ。

## 任务与范围

读取流程为 health → 已加入群列表 → 验证清单目标 → 分群 JSON 导出 → 轮询原任务 → 校验输出。

QCE v6.4.3 导出接口使用 Unix 毫秒，正文范围以服务器结果再校验。默认跳过 image/video/audio/file 的新下载；上游已缓存的附件可能仍被复制到私有导出目录，不将其当作已识别内容。任务返回的 filePath 必须位于本批工作目录中，不能根据消息或未知下载链接读取任意本地文件。

列群、导出和恢复命令均在本机执行。任务未知或超时应保留任务 ID，恢复轮询，不重复 POST。0 条、后端历史不可访问、任务失败及解析错误应分别报告。
