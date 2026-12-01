# WPS Local Image Re-upload

一个 Codex skill，用于修复 Markdown 导入 WPS 智能文档后出现的“图片上传失败”。

它会先解析本地 Markdown，建立逐次引用的图片清单，再通过已登录的 WPS 网页编辑器按语义位置补传图片。对于同一文件在文档中的多次引用，会保留为多个独立任务，不会错误去重。

## 主要改进

- 优先试用 WPS 原位重新上传，减少插入和删除操作。
- 使用标题路径、上下文、引用序号和列表层级定位，不依赖易变坐标。
- 串行处理虚拟化编辑器，并支持检查点和中断恢复。
- 回退流程在删除失败占位块前后分别重载验证。
- 云端删除前要求明确确认。
- 支持 Markdown 行内图片、引用式图片和 HTML `<img>`。

## 仓库结构

```text
.
|-- SKILL.md
|-- agents/
|   `-- openai.yaml
|-- scripts/
|   `-- build_image_manifest.py
`-- tests/
```

## 安装

将仓库直接克隆到个人 Codex skills 目录：

```powershell
git clone https://github.com/OWNER/wps-local-image-reupload.git `
  "$env:USERPROFILE\.codex\skills\wps-local-image-reupload"
```

也可以克隆到其他目录，再把仓库目录链接或复制到 `~/.codex/skills/`。

## 使用

向 Codex 提供源 Markdown 文件和可编辑的 WPS 智能文档链接，例如：

```text
使用 $wps-local-image-reupload，把这份 Markdown 中上传失败的本地图片重新补传到指定 WPS 智能文档。
```

清单脚本也可以独立运行：

```powershell
python scripts/build_image_manifest.py "C:\path\notes.md" `
  --output "C:\path\wps-image-manifest.json"
```

支持 PNG、JPEG、GIF、BMP、WebP 和 SVG。脚本无第三方 Python 依赖；缺失、不可读或无法识别为图片的本地文件会导致非零退出码。

## 测试

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions 会在 push 和 pull request 时运行同一组测试。

## 安全边界

技能只处理用户指定的 Markdown、本地图片和 WPS 文档。上传与删除分阶段执行；旧失败占位块只有在新图片经重载确认已持久化，并取得删除确认后才会清理。
