# LiuSkills

本仓库备份用户明确指定的技能。同步授权登记在 [sync-whitelist.json](sync-whitelist.json)，白名单仅包含明确授权登记的技能；仓库已有其他目录保持各自原有状态。

## 同步白名单

| 技能名称 | 来源 Agent | 原始路径 | 目标相对路径 |
| --- | --- | --- | --- |
| `orca-plan-review-execute` | Codex | `C:/Users/86153/.codex/skills/orca-plan-review-execute` | `orca-plan-review-execute` |
| `main-agent-codex-workers` | Codex | `C:/Users/86153/.codex/skills/main-agent-codex-workers` | `main-agent-codex-workers` |
| `banana-image` | Codex | `C:/Users/86153/.codex/skills/banana-image` | `banana-image` |
| `gpt-image` | Codex | `C:/Users/86153/.codex/skills/gpt-image` | `gpt-image` |

当前白名单登记 4 项技能、共 10 个文件。每项技能的整体内容 SHA256：

| 技能名称 | 文件数 | 内容 SHA256 |
| --- | --- | --- |
| `orca-plan-review-execute` | 2 | `e9c3fcc8648e5b5363dc56e9732d2724d38d51297123a94b819a7eda929db1e7` |
| `main-agent-codex-workers` | 2 | `e1b38e2f52d2e4f0cccc53dc6913db09055933b70a275463f590cd9e71155ae7` |
| `banana-image` | 3 | `46e0b0a52c501a8ae1e5165ebb9f3663841a35d603b0fcd3b56b3deb19afbc91` |
| `gpt-image` | 3 | `42fdd3a50d70cc6885da5eceffc942218c265032b953cd569b07a53a551f6b95` |

逐文件 SHA256 和字节数记录在白名单的 `skills[].files`。同步按来源文件的原始字节复制，并保留目标独有文件及存在人工修改的原版本；冲突、排除项和未删除的旧备份应在同步报告中单独说明。本次新增的两个技能各排除 `scripts/__pycache__/generate.cpython-314.pyc`（Python 缓存），每项同步 `SKILL.md`、`agents/openai.yaml` 和 `scripts/generate.py`；没有链接、冲突或目标独有文件。

## 生图技能调用行为

| 技能 | 功能与接口 |
| --- | --- |
| `banana-image` | 通过配置的 Banana 中转站进行文生图，使用 Gemini 原生生图接口；比例与分辨率采用接口默认值。 |
| `gpt-image` | 通过配置的 GPT 中转站进行文生图，使用 `/v1/images/generations`；当前支持 `1024x1024`。仅使用 `GPT_IMAGE_BASE_URL`、`GPT_IMAGE_API_KEY` 两个环境变量，本文不记录其实际值。 |

两者均仅手动调用，先执行 `status`、`models` 检查并列出参数菜单，等待用户选择后才调用 `generate`，即使首次已附完整参数也先展示菜单。菜单包含“提示词（可选）”：用户提供完整提示词时按文档要求原样写入提示词文件；未提供或明确选择“自动”时由 Agent 根据上下文编写，后续省略该项沿用已有提示词。多张图片顺序请求，失败不自动重试。

源行为差异：两份脚本的 `read_prompt` 均使用 `.strip()`，因此发送前会去除提示词首尾空白，与文档要求的严格原样保留存在差异；备份保留原始实现，不在同步中修复。源文档中的无凭据占位符赋值示例和公开站点说明原样保留；不备份实际环境配置或凭据。本次同步没有运行脚本、生图或调用付费 API。

## 哈希复算

相对路径使用 `/`，按 Unicode 码点升序排序。每个文件生成 `相对路径 + NUL + 小写文件 SHA256 + LF`，将所有记录编码为 UTF-8 并拼接，对拼接后的字节计算 SHA256；NUL 为单字节 `0x00`，LF 为单字节 `0x0a`。清单包含本次实际同步的技能文件，白名单和本 README 作为登记文件单独保存。

在仓库根目录运行以下 Python 代码，可核验文件清单、逐文件字节哈希和整体摘要：

```python
from pathlib import Path
import hashlib
import json

registry = json.loads(Path("sync-whitelist.json").read_text(encoding="utf-8"))
required = {"orca-plan-review-execute", "main-agent-codex-workers", "banana-image", "gpt-image"}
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

登记不包含每次运行的时间戳；来源、内容和登记均未变化时保持文件不动。技能目录在 `.gitattributes` 中关闭 Git 文本换行转换；提交前应核验暂存区中技能文件的原始字节与清单一致，确保备份哈希可复核。
