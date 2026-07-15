# export-codex-chat

将当前 Codex 对话导出为可移植的 UTF-8 Markdown 记录，不包含工具轨迹、提示词、推理或状态记录。

## 文件

- [SKILL.md](../../../skills/export-codex-chat/SKILL.md)：英文生效版 Codex 技能定义。
- [SKILL.md](SKILL.md)：中文参考副本。
- [scripts/export_current_thread.py](../../../skills/export-codex-chat/scripts/export_current_thread.py)：仅依赖 Python 标准库的导出器。

## 环境要求

Python 3.9 或更高版本。导出器使用 `CODEX_THREAD_ID` 定位当前 rollout JSONL；导出历史会话时需明确传入 `--session`。

## 手动调用

```powershell
py -3 .\skills\export-codex-chat\scripts\export_current_thread.py --topic "会话导出"
```

主题由当前 AI 提供，脚本不会自行推断主题。

[English](../../../skills/export-codex-chat/README.md)
