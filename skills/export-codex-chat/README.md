# export-codex-chat

Export the current Codex conversation into a portable UTF-8 Markdown transcript without tool traces, prompts, reasoning, or status records.

## Files

- [SKILL.md](SKILL.md): English active Codex skill definition.
- [SKILL.zh-CN.md](SKILL.zh-CN.md): Chinese reference copy.
- [scripts/export_current_thread.py](scripts/export_current_thread.py): standard-library-only exporter.

## Requirements

Python 3.9 or later. The exporter uses `CODEX_THREAD_ID` to resolve the active rollout JSONL. For historical exports, pass `--session` explicitly.

## Manual Usage

```powershell
py -3 .\scripts\export_current_thread.py --topic "会话导出"
```

The topic is intentionally supplied by the active AI, not inferred by the script.

[中文说明](README.zh-CN.md)
