# LiuSkills

本仓库备份用户明确指定的技能。同步授权登记在 [sync-whitelist.json](sync-whitelist.json)，白名单仅包含明确授权登记的技能；仓库已有其他目录保持各自原有状态。

## 同步白名单

| 技能名称 | 来源 Agent | 原始路径 | 目标相对路径 |
| --- | --- | --- | --- |
| `orca-plan-review-execute` | Codex | `C:/Users/86153/.codex/skills/orca-plan-review-execute` | `orca-plan-review-execute` |
| `main-agent-codex-workers` | Codex | `C:/Users/86153/.skills-manager/skills/main-agent-codex-workers` | `main-agent-codex-workers` |
| `banana-image` | Codex | `C:/Users/86153/.codex/skills/banana-image` | `banana-image` |
| `gpt-image` | Codex | `C:/Users/86153/.codex/skills/gpt-image` | `gpt-image` |
| `mot-innovation-loop` | Codex | `C:/Users/86153/.codex/skills/mot-innovation-loop` | `mot-innovation-loop` |
| `codabench-submit-eval` | Codex | `C:/Users/86153/.skills-manager/skills/codabench-submit-eval` | `codabench-submit-eval` |

当前白名单登记 6 项技能、共 38 个文件。每项技能的整体内容 SHA256：

| 技能名称 | 文件数 | 内容 SHA256 |
| --- | --- | --- |
| `orca-plan-review-execute` | 2 | `e9c3fcc8648e5b5363dc56e9732d2724d38d51297123a94b819a7eda929db1e7` |
| `main-agent-codex-workers` | 2 | `06ab116a3ef62f8404388a6387c74b26cec000273748f4c8434008ac3eace4d5` |
| `banana-image` | 3 | `2c66d6813057e356302982e771faccc135c861276f2816431523181de39bd75a` |
| `gpt-image` | 3 | `d1707753149778d2d0e4b90df82a02fe7ce1f8e5614554f6bc81628b499299f7` |
| `mot-innovation-loop` | 2 | `c7e098b347471a837bb4258b52a71dc73bacc75ad1bfc716a04ebdd8ce5f5b63` |
| `codabench-submit-eval` | 26 | `37357018e1bd9b844619f192344dfafe917d5f886239c48a60b8a0238842b7a6` |

逐文件 SHA256 和字节数记录在白名单的 `skills[].files`。同步按来源文件的原始字节复制，并保留目标独有文件及存在人工修改的原版本；冲突、排除项和未删除的旧备份应在同步报告中单独说明。本次新增的两个技能各排除 `scripts/__pycache__/generate.cpython-314.pyc`（Python 缓存），每项同步 `SKILL.md`、`agents/openai.yaml` 和 `scripts/generate.py`；没有链接、冲突或目标独有文件。

## 主 Agent 与 Codex worker

`main-agent-codex-workers` 的实际来源由 Skills Manager 管理；`C:/Users/86153/.codex/skills/main-agent-codex-workers` 是指向表中源目录的 Junction。备份直接读取该 Skills Manager 源目录。

主 agent 负责方案、实现、诊断、决策与验收，可直接启动多个 worker 并行处理独立杂活；有依赖的任务按顺序派发，输出路径不得冲突。固定使用 `--agent codex --model gpt-6.1-sol --effort high`。Worker 自行负责执行、等待、状态检查和结果收集，主 agent 核验结果后再采用。

**所有 worker 必须用中文回答**，包括进度、异常反馈和最终汇报；主 agent 每次派工都须明确要求。代码、命令、路径、标识符和引用的原始日志保留原文。

## 生图技能调用行为

| 技能 | 功能与接口 |
| --- | --- |
| `banana-image` | 通过配置的 Banana 中转站进行文生图，使用 Gemini 原生生图接口；比例与分辨率采用接口默认值。 |
| `gpt-image` | 通过配置的 GPT 中转站进行文生图，使用 `/v1/images/generations`；当前支持 `1024x1024`。仅使用 `GPT_IMAGE_BASE_URL`、`GPT_IMAGE_API_KEY` 两个环境变量，本文不记录其实际值。 |

两者均仅手动调用，先执行 `status`、`models` 检查并列出参数菜单，等待用户选择后才调用 `generate`，即使首次已附完整参数也先展示菜单。菜单包含“提示词（可选）”：用户提供完整提示词时按文档要求原样写入提示词文件；未提供或明确选择“自动”时由 Agent 根据上下文编写，后续省略该项沿用已有提示词。多张图片顺序请求，失败不自动重试。

提示词读取行为：两份脚本的 `read_prompt` 均以 `utf-8-sig` 和 `newline=""` 读取，移除可选 UTF-8 BOM，保留提示词首尾空白及原始换行；仅用 `prompt.strip()` 判断并拒绝全空白输入，返回未经裁剪的提示词。源文档中的无凭据占位符赋值示例和公开站点说明原样保留；不备份实际环境配置或凭据。本次同步没有运行脚本、生图或调用付费 API。

## MOT 创新快速迭代

`mot-innovation-loop` 用于实现有依据的算法候选，按任务约定完成多数据集对照验证并持续迭代，达标后按授权开展最终评测。数据集、基线、指标和有效性门槛由当前任务及项目约定，不绑定创新点编号或特定研究阶段；技能正文按来源原样备份。

## Codabench 提交与评估

`codabench-submit-eval` 是由 Skills Manager 管理的 Codex 技能。用户指定的 `C:/Users/86153/.codex/skills/codabench-submit-eval` 是指向表中来源目录的 Junction，沿用同一来源登记和目标。当前入口由当前 Agent 直接执行，不调用子 Agent；按当前任务清单提交、跟踪并返回评分，开始和阶段变化时说明进度，持续工作或等待时每 60 秒内更新，最终按包或轮次返回标识、状态、实际评分及必要的简短原因。

浏览器品牌和自动化工具不作限定，优先使用用户指定的兼容环境，仍须支持现有 guard 的 CDP 请求拦截和事件监控。新增 `scripts/browser.mjs` 提供 `withBrowserContext(context)`，将调用方提供的 Playwright Chromium 浏览器上下文接入 `withPage`；适配器只创建和关闭本次专用页，保护能力不足或初始化失败时停止。

当前实现使用 `scripts/runner.mjs` 固定入口，通过 `allowlist.mjs` 的 8 个完整地址及 `guard.mjs` 限制导航，禁止所有比赛的 `pages-tab`，拦截异常时停止任务。任务内按真实文件路径和轮次防重，恢复沿用同一 token 与临时状态，接收不明时只核对、不重传。DanceTrack 登录及新增上传前按账号原顺序筛选，跳过总额度已满账号；任何阶段确认总额度已满须写回并回读，每日额度不得误标，旧编号返回原账号取分。

本项登记共 26 个文件：16 个当前源文件（含 9 份 `.mjs` 脚本与测试源码），另原样保留源已移除的 10 个历史备份文件。保留项为技能内 `README.md`、5 份旧参考文档和 4 份 Python 文件；完整相对路径见同步报告。历史内容不代表当前入口，旧链接或约束差异仅记录、不改写。当前来源未发现需排除的文件；账号、凭据、测试包、评估产物、日志、临时状态、缓存、依赖和 `.git` 不纳入备份。整体摘要包含当前源文件及保留历史文件。

## 哈希复算

相对路径使用 `/`，按 Unicode 码点升序排序。每个文件生成 `相对路径 + NUL + 小写文件 SHA256 + LF`，将所有记录编码为 UTF-8 并拼接，对拼接后的字节计算 SHA256；NUL 为单字节 `0x00`，LF 为单字节 `0x0a`。清单包含本次实际同步的技能文件，白名单和本 README 作为登记文件单独保存。

在仓库根目录运行以下 Python 代码，可核验文件清单、逐文件字节哈希和整体摘要：

```python
from pathlib import Path
import hashlib
import json

registry = json.loads(Path("sync-whitelist.json").read_text(encoding="utf-8"))
required = {"orca-plan-review-execute", "main-agent-codex-workers", "banana-image", "gpt-image", "mot-innovation-loop", "codabench-submit-eval"}
assert required <= {skill["name"] for skill in registry["skills"]}
for skill in registry["skills"]:
    root = Path(skill["target_path"])
    expected = sorted(item["path"] for item in skill["files"])
    actual = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    assert actual == expected, (actual, expected)
    assert len(expected) == skill["file_count"]
    records = []
    for item in sorted(skill["files"], key=lambda item: item["path"]):
        data = (root / item["path"]).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        assert len(data) == item["size_bytes"]
        assert digest == item["sha256"], item["path"]
        records.append((item["path"] + "\0" + digest + "\n").encode("utf-8"))
    overall = hashlib.sha256(b"".join(records)).hexdigest()
    assert overall == skill["content_sha256"]
    print(skill["name"], overall)
```

登记不包含每次运行的时间戳；来源、内容和登记均未变化时保持文件不动。原有白名单技能在根 `.gitattributes` 中关闭 Git 文本换行转换；`codabench-submit-eval` 原样保留来源的 `* text=auto eol=lf`，当前 16 个源文件均为 UTF-8、LF，另有 10 个原样保留的历史文件纳入本项清单。提交前应核验暂存区中技能文件的原始字节与清单一致，确保备份哈希可复核。
