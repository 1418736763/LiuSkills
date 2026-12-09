# LiuSkills

本仓库备份用户明确指定的技能。同步授权登记在 [sync-whitelist.json](sync-whitelist.json)，白名单仅包含明确授权登记的技能；仓库已有其他目录保持各自原有状态。

## 同步白名单

| 技能名称 | 来源 Agent | 原始路径 | 目标相对路径 |
| --- | --- | --- | --- |
| `orca-plan-review-execute` | Codex | `C:/Users/86153/.codex/skills/orca-plan-review-execute` | `orca-plan-review-execute` |

当前登记 2 个文件，整体内容 SHA256：

```text
e9c3fcc8648e5b5363dc56e9732d2724d38d51297123a94b819a7eda929db1e7
```

逐文件 SHA256 和字节数记录在白名单的 `skills[].files`。同步按来源文件的原始字节复制，并保留目标独有文件及存在人工修改的原版本；冲突、排除项和未删除的旧备份应在同步报告中单独说明。本次来源没有排除项、链接或目标独有文件。

## 哈希复算

相对路径使用 `/`，按 Unicode 码点升序排序。每个文件生成 `相对路径 + NUL + 小写文件 SHA256 + LF`，将所有记录编码为 UTF-8 并拼接，对拼接后的字节计算 SHA256；NUL 为单字节 `0x00`，LF 为单字节 `0x0a`。清单包含本次实际同步的技能文件，白名单和本 README 作为登记文件单独保存。

在仓库根目录运行以下 Python 代码，可核验文件清单、逐文件字节哈希和整体摘要：

```python
from pathlib import Path
import hashlib
import json

registry = json.loads(Path("sync-whitelist.json").read_text(encoding="utf-8"))
skill = next(s for s in registry["skills"] if s["name"] == "orca-plan-review-execute")
root = Path(skill["target_path"])
expected = sorted(item["path"] for item in skill["files"])
actual = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
assert actual == expected, (actual, expected)
records = []
for item in sorted(skill["files"], key=lambda item: item["path"]):
    data = (root / item["path"]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert len(data) == item["size_bytes"]
    assert digest == item["sha256"], item["path"]
    records.append((item["path"] + "\0" + digest + "\n").encode("utf-8"))
overall = hashlib.sha256(b"".join(records)).hexdigest()
assert overall == skill["content_sha256"]
print(overall)
```

登记不包含每次运行的时间戳；来源、内容和登记均未变化时保持文件不动。技能目录在 `.gitattributes` 中关闭 Git 文本换行转换；提交前应核验暂存区中技能文件的原始字节与清单一致，确保备份哈希可复核。
