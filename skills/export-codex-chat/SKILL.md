---
name: export-codex-chat
description: Export the current Codex thread as a UTF-8 Markdown transcript. It clearly separates user and AI messages, merges consecutive AI messages, records timestamps and response durations, and shows model and estimated token usage when present. Commands, tool calls, reasoning, and status records are excluded. Use when the user asks to save, export, archive, or convert the current Codex conversation.
---

# Export the Current Codex Thread

Use the bundled Python script to export the thread that triggered this skill:

```powershell
py -3 "<skill-directory>\scripts\export_current_thread.py" --topic "<a concise topic inferred by the current model>"
```

Before running it, verify that Python 3.9+ is available (`py -3` or `python`). If no usable Python environment is available, immediately report `No Python 3.9+ environment was detected. Install Python and try again.` and stop the export flow. First read the first visible user message in the current thread and summarize it as a short, accurate Chinese topic phrase (preferably 2-12 Chinese characters), then pass it as `--topic`. Do not concatenate keywords or copy the first sentence verbatim. The Python script does not summarize topics; it only sanitizes the file name and appends the timestamp. Replace `<skill-directory>` with this skill's directory. The script selects the current thread through `CODEX_THREAD_ID` and the session's `session_meta` record. When a thread ID exists, do not guess the newest rollout file from its modification time.

## Responsibilities

- Current AI: identify whether the user is asking to export the current thread; read the first visible user message and summarize `--topic`; use `--session` only when the user explicitly asks for a historical session; choose `--output` or `--open` when needed.
- Python script: read the current JSONL; filter injected AGENTS/environment context; identify and merge `subagent_notification` records; merge consecutive assistant messages; read model, reasoning level, and token records; and generate UTF-8 Markdown. Other than file-name sanitization, it performs no semantic topic inference.

## Output

- By default, write to `$CODEX_HOME/exports/<AI-inferred-topic>_<MMDDHHmm>.md`, for example `子智能体设置_07150912.md`.
- The current AI must infer the topic from the first user message. The script does not infer it, only sanitizes invalid file-name characters and limits length. If the first message has no timestamp, use `00000000`; do not invent a timestamp.
- Use UTF-8 without a BOM so Chinese text displays correctly in different editors.
- Use compact outer headings: `用户 01`, `助手 01`, and so on.
- Outline headings contain only their compact numbers, without a message preview.
- Put every message body in a `text` code fence so body Markdown cannot affect the outline.
- Merge consecutive AI messages under one heading; separate their bodies with `---`.
- Under an assistant group heading, show the final reply time, response duration from the user message through the end of the group, model, and usage before the reply body. Do not show interval durations.
- Read only `response_item` records whose role is `user` or `assistant`.
- Ignore automatically injected `# AGENTS.md instructions`, `<INSTRUCTIONS>...</INSTRUCTIONS>`, and `<environment_context>...</environment_context>` in the first user slot, as well as standalone environment-context records. Filter only a first message that has these markers together, to avoid deleting later user content.
- Treat a record wrapped in `<subagent_notification>` as a subagent result rather than a user message. Extract `status.completed` (or failure information), merge it into one `text` code block, and place it after the matching assistant group's status line and before regular assistant text.
- Show model and estimated token usage only once in each consecutive AI group's status line.
- Show time, response duration, model, and usage horizontally on one line, separated with `·`. Usage includes `Input`, cache-hit rate, and `Output`; `Output` is response output plus reasoning output. Format large values compactly with `K` or `M`.
- After the source at the top of the document, show total `Input`, `Cache`, `Output`, `Reasoning`, and `Total` as vertical lines.
- Read model and reasoning level directly from the group's `turn_context` record. When both `model` and `effort` exist, render `model(effort)`; omit missing fields and do not infer them.
- In JSONL order, assign each `token_count` record to the latest preceding visible assistant message in the same turn, then sum `last_token_usage.total_tokens`. This is a group-level estimate, not exact per-message usage. Omit it when fields are absent.
- Do not write raw `token_count` records or the count of raw records into Markdown.
- Exclude developer and system prompts, reasoning records, custom tool calls, function calls, command output, and other event/status records.
- Never modify or delete source JSONL session files.

## Options

Use `--session PATH` only when the user explicitly asks to export a historical session. Use `--output PATH` to choose the Markdown output path, and `--open` to open it after export:

```powershell
py -3 "<skill-directory>\scripts\export_current_thread.py" --session "C:\path\rollout-...jsonl" --topic "<a concise topic inferred by the current model>" --output "C:\path\chat.md" --open
```

If `CODEX_THREAD_ID` is unavailable and `--session` was not provided, report the error and stop. Do not guess a session file.
