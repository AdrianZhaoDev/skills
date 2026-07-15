# Codex 技能集

[English](../README.md)

这是一个面向 Codex 的实用技能集合。每个技能均可独立复制到 Codex 技能目录中使用。

## 技能目录

| 技能 | 说明 |
| --- | --- |
| [export-codex-chat](skills/export-codex-chat/README.md) | 将当前 Codex 线程导出为整洁的 UTF-8 Markdown 对话记录。 |

## 安装技能

克隆本仓库后，将所需技能目录复制到 Codex 技能目录：

```powershell
git clone git@github.com:AdrianZhaoDev/skills.git
Copy-Item -Recurse .\skills\export-codex-chat "$CODEX_HOME\skills\export-codex-chat"
```

Codex 以英文 [`SKILL.md`](../skills/export-codex-chat/SKILL.md) 作为生效的技能定义。中文文档统一置于 `cn/` 目录。

## 许可证

本仓库采用 [MIT License](../LICENSE)。
