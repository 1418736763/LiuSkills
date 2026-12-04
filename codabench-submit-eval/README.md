# codabench-submit-eval

通过 Codex 内置浏览器提交已有 Codabench 结果 ZIP、跟踪评测、归档实际指标并断点续跑。包含独立的本地账本助手，不负责训练、生成跟踪结果或注册激活站点账号。

仓库：<https://gitee.com/lxymeteor-shower/codabench-submit-eval>

## 安装与调用

将仓库克隆到 Codex 的 skills 目录，目标目录需尚不存在。Windows PowerShell 示例：

```powershell
git clone https://gitee.com/lxymeteor-shower/codabench-submit-eval.git "$env:USERPROFILE\.codex\skills\codabench-submit-eval"
```

已安装时在该目录运行 `git pull --ff-only`，先保留本地修改。使用自定义 `CODEX_HOME` 时，将目标改为其 `skills/codabench-submit-eval`。

在 Codex 中调用 `$codabench-submit-eval`，提供比赛/阶段、已有 ZIP 或 manifest、结果保存位置和授权账号范围。官网操作需要当前环境提供 `mcp__cua_repl.js` 与内置 `iab` 浏览器；详细流程以 [SKILL.md](SKILL.md) 为准。维护或测试本仓库不会执行真实上传。

需要读取评估账号文件时，默认使用当前待评估项目根目录中的账号文件，沿用实际文件名；该目录以评估任务的项目路径为准，不是本 skill 的源码或安装目录。用户明确指定其他路径时优先使用指定路径；文件缺失或候选不唯一时确认具体文件。

评估结束时先保存提交编号、状态、指标、原始证据和结果汇总，未完成项记录阻塞与续跑入口；确认落盘后关闭用于评估的内置 `iab` 浏览器全部页面（包含原有标签页），核验关闭结果并交付本地记录链接。

## 支持的评分来源

| 数据集 | 本地助手支持的证据 | 范围与精度 |
|---|---|---|
| DanceTrack | `ui_logs` | 最终 `Scores:` 字典及 `Scoring complete`；见 [参考](references/dancetrack.md)。 |
| SportsMOT | `downloaded_artifact` / `key_value_scores_txt_v1` | 已验证的评分 ZIP，保留 `scores.txt` 原始精度；见 [参考](references/sportsmot.md)。 |
| MOT17 | `page_scores` / `mot17_hota_row_v1` | 比赛 10049、Testing Phase、test，仅页面一位小数 HOTA；见 [参考](references/mot17.md)。 |

其他比赛、阶段或证据格式先按 [扩展契约](references/adding-dataset.md) 核验，不能直接套用上述解析器。页面证据依靠对应提交行绑定身份，不证明服务器评分包字节，也不提供未显示的指标。

## 本地账本

Python 3.10 或更新版本，无第三方运行依赖；目前在 Python 3.14 上验证。命令在仓库根目录运行，manifest 与 capture 格式见 [ledger-format.md](references/ledger-format.md)。

```text
python scripts/evaluation_ledger.py prepare --manifest /absolute/manifest.json --state-dir /absolute/evaluation
python scripts/evaluation_ledger.py record --state-dir /absolute/evaluation --capture /absolute/capture.json
python scripts/evaluation_ledger.py export --state-dir /absolute/evaluation
```

助手核验本地 ZIP CRC、成员和 SHA256，保存提交编号与原始证据，导出 `evaluation.csv` 和 `summary.json`。同一提交可重复更新，拒绝冲突成绩；重试已失败项需用户授权并显式使用 `--retry-failed`。脚本不联网、不登录，也不上传文件。

实际评测数据保存在独立任务目录，不纳入本仓库。凭据、邮箱清单、cookie、激活链接及私有签名下载地址不得提交到 Git。方法名和速度的当前用户偏好见 SKILL.md；随机速度有非实测来源标记，不用于速度比较或论文结论。

## 开发验证

```text
python -B -m unittest discover -s scripts -p "test_*.py" -v
git diff --check
```

测试仅在临时目录生成合成样例，覆盖日志、下载评分 ZIP、MOT17 页面证据、幂等、冲突拒绝和失败重试，不访问官网。若安装了 Codex 内置 skill-creator，可另外用其 `scripts/quick_validate.py` 检查技能结构；Windows 中文环境建议通过 `python -X utf8` 调用该验证器。

仓库采用 UTF-8 文本与 LF 换行；Python 缓存、虚拟环境和常用本地任务目录由 `.gitignore` 排除。
