#!/usr/bin/env python3
"""Export a Codex session JSONL file as a readable user/AI Markdown chat."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
from typing import Iterable, Optional



@dataclass
class Message:
    role: str
    text: str
    timestamp: Optional[dt.datetime]
    line_number: int
    context_index: Optional[int]


@dataclass
class TurnContext:
    line_number: int
    timestamp: Optional[str]
    turn_id: object
    model: object
    effort: object
    model_context_window: object
    multi_agent_version: object


@dataclass
class TokenCount:
    line_number: int
    timestamp: Optional[str]
    info: dict[str, object]
    context_index: Optional[int]


def codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    return Path(configured).expanduser() if configured else Path.home() / ".codex"


def parse_timestamp(value: object) -> Optional[dt.datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def iter_json_records(path: Path) -> Iterable[tuple[int, dict]]:
    with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield line_number, record


def session_id_matches(path: Path, thread_id: str) -> bool:
    if thread_id in path.name:
        return True
    try:
        for _, record in iter_json_records(path):
            if record.get("type") != "session_meta":
                continue
            payload = record.get("payload") or {}
            return payload.get("session_id") == thread_id
    except OSError:
        return False
    return False


def resolve_session(explicit: Optional[Path], home: Path, thread_id: Optional[str]) -> tuple[Path, str]:
    if explicit is not None:
        path = explicit.expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Session file not found: {path}")
        return path, thread_id or path.stem

    if not thread_id:
        raise RuntimeError(
            "CODEX_THREAD_ID is not set; pass --session PATH to select a historical session."
        )

    sessions_root = home / "sessions"
    if not sessions_root.is_dir():
        raise FileNotFoundError(f"Codex sessions directory not found: {sessions_root}")

    candidates = sorted(
        sessions_root.rglob("rollout-*.jsonl"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    for candidate in candidates:
        if session_id_matches(candidate, thread_id):
            return candidate, thread_id

    raise FileNotFoundError(f"No session file found for CODEX_THREAD_ID={thread_id}")


def text_from_content(content: object, allowed_types: set[str]) -> str:
    if isinstance(content, dict):
        items = [content]
    elif isinstance(content, list):
        items = content
    else:
        items = []

    parts: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("type") not in allowed_types:
            continue
        text = item.get("text")
        if isinstance(text, str) and text.strip():
            parts.append(text.strip())
    return "\n".join(parts).strip()


def is_environment_context(text: str) -> bool:
    return (
        re.fullmatch(r"\s*<environment_context>.*</environment_context>\s*", text, re.DOTALL)
        is not None
    )


def is_initial_automatic_context(text: str) -> bool:
    """识别首条用户槽位中的 AGENTS.md 与环境自动注入内容。"""
    normalized = text.lower()
    prefix = text.lstrip()[:240].lower()
    return (
        prefix.startswith("# agents.md instructions")
        and "<instructions>" in normalized
        and "</instructions>" in normalized
        and "<environment_context>" in normalized
        and "</environment_context>" in normalized
    )


def subagent_notification_body(text: str) -> Optional[str]:
    match = re.fullmatch(
        r"\s*<subagent_notification>\s*(.*?)\s*</subagent_notification>\s*",
        text,
        re.DOTALL,
    )
    if match is None:
        return None

    body = match.group(1).strip()
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return body or None

    if isinstance(payload, dict):
        status = payload.get("status")
        if isinstance(status, dict):
            for key in ("completed", "failed", "error"):
                value = status.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        for key in ("message", "text"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return body or None


def collect_session_data(
    path: Path,
) -> tuple[list[Message], list[TurnContext], list[TokenCount], int]:
    messages: list[Message] = []
    turn_contexts: list[TurnContext] = []
    token_counts: list[TokenCount] = []
    malformed_lines = 0
    current_context_index: Optional[int] = None
    seen_visible_user_message = False

    with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                malformed_lines += 1
                continue

            if not isinstance(record, dict):
                continue

            record_type = record.get("type")
            if record_type == "turn_context":
                payload = record.get("payload")
                if isinstance(payload, dict):
                    turn_contexts.append(
                        TurnContext(
                            line_number=line_number,
                            timestamp=(
                                record.get("timestamp")
                                if isinstance(record.get("timestamp"), str)
                                else None
                            ),
                            turn_id=payload.get("turn_id"),
                            model=payload.get("model"),
                            effort=payload.get("effort"),
                            model_context_window=payload.get("model_context_window"),
                            multi_agent_version=payload.get("multi_agent_version"),
                        )
                    )
                    current_context_index = len(turn_contexts) - 1
                continue

            if record_type == "event_msg":
                payload = record.get("payload")
                if isinstance(payload, dict) and payload.get("type") == "token_count":
                    info = payload.get("info")
                    token_counts.append(
                        TokenCount(
                            line_number=line_number,
                            timestamp=(
                                record.get("timestamp")
                                if isinstance(record.get("timestamp"), str)
                                else None
                            ),
                            info=dict(info) if isinstance(info, dict) else {},
                            context_index=current_context_index,
                        )
                    )
                continue

            if record_type != "response_item":
                continue
            payload = record.get("payload")
            if not isinstance(payload, dict) or payload.get("type") != "message":
                continue

            role = payload.get("role")
            if role == "user":
                allowed_types = {"input_text"}
            elif role == "assistant":
                allowed_types = {"output_text"}
            else:
                continue

            text = text_from_content(payload.get("content"), allowed_types)
            if text:
                message_role = role
                if role == "user":
                    notification = subagent_notification_body(text)
                    if notification is not None:
                        message_role = "subagent"
                        text = notification
                    else:
                        if is_environment_context(text):
                            continue
                        if not seen_visible_user_message and is_initial_automatic_context(text):
                            continue
                        seen_visible_user_message = True
                messages.append(
                    Message(
                        role=message_role,
                        text=text,
                        timestamp=parse_timestamp(record.get("timestamp")),
                        line_number=line_number,
                        context_index=current_context_index,
                    )
                )

    return messages, turn_contexts, token_counts, malformed_lines


def format_timestamp(value: Optional[dt.datetime]) -> str:
    if value is None:
        return "时间未知"
    local = value.astimezone()
    return f"{local.month:02d}-{local.day:02d} {local.hour}:{local.minute:02d}"


def format_duration(seconds: float) -> str:
    if seconds < 1:
        return f"{max(1, round(seconds * 1000))}毫秒"
    if seconds < 60:
        return f"{max(1, round(seconds))}秒"
    minutes, remainder = divmod(max(1, round(seconds)), 60)
    if remainder == 0:
        return f"{minutes}分"
    return f"{minutes}分 {remainder}秒"


def code_fence_for(text: str) -> str:
    longest_run = max((len(match.group(0)) for match in re.finditer(r"`+", text)), default=0)
    return "`" * max(3, longest_run + 1)


def preview_char_width(char: str) -> int:
    if char.isascii():
        return 1
    try:
        return 2 if len(char.encode("gbk")) > 1 else 1
    except UnicodeEncodeError:
        return 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1


def display_width_prefix(text: str, max_width: int) -> str:
    compact = " ".join(text.split())
    parts: list[str] = []
    used_width = 0
    for char in compact:
        char_width = preview_char_width(char)
        if used_width + char_width > max_width:
            break
        parts.append(char)
        used_width += char_width
    return "".join(parts)


def safe_filename_topic(topic: str) -> str:
    topic = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "", topic)
    topic = re.sub(r"\s+", "", topic).strip(".")
    if not topic:
        return "未命名对话"
    # 模型负责概括；脚本只限制长度，避免主题词条造成异常长文件名。
    return display_width_prefix(topic, 32) or "未命名对话"


def filename_timestamp(value: Optional[dt.datetime]) -> str:
    if value is None:
        return "00000000"
    local = value.astimezone()
    return local.strftime("%m%d%H%M")


def default_output_filename(messages: list[Message], topic: Optional[str]) -> str:
    first_user = next((message for message in messages if message.role == "user"), None)
    if first_user is None:
        return "未命名对话_00000000.md"
    safe_topic = safe_filename_topic(topic or "")
    return f"{safe_topic}_{filename_timestamp(first_user.timestamp)}.md"


def display_value(value: object) -> str:
    if value is None:
        return "未提供"
    return str(value)


TOKEN_USAGE_FIELDS = (
    ("输入", "input_tokens"),
    ("缓存输入", "cached_input_tokens"),
    ("输出", "output_tokens"),
    ("推理", "reasoning_output_tokens"),
    ("总计", "total_tokens"),
)


def add_usage(summary: dict[str, int], token_count: TokenCount) -> None:
    usage = token_count.info.get("last_token_usage")
    if not isinstance(usage, dict):
        return

    for _, key in TOKEN_USAGE_FIELDS:
        value = usage.get(key)
        if type(value) is int:
            summary[key] = summary.get(key, 0) + value


def usage_by_message(
    messages: list[Message], token_counts: list[TokenCount]
) -> dict[int, dict[str, int]]:
    """Attach token events to the latest visible assistant before each event.

    The JSONL has no message ID on token_count records. This is therefore an
    ordered approximation, and events after a visible user message stay
    unassigned until a later assistant message appears.
    """
    result: dict[int, dict[str, int]] = {}
    for token_count in token_counts:
        candidate_index: Optional[int] = None
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if message.line_number >= token_count.line_number:
                continue
            if message.context_index != token_count.context_index:
                continue
            if message.role in {"user", "subagent"}:
                break
            if message.role == "assistant":
                candidate_index = index
                break

        if candidate_index is None:
            continue
        summary = result.setdefault(candidate_index, {})
        add_usage(summary, token_count)
    return result


def group_usage(
    messages: list[Message], index: int, per_message: dict[int, dict[str, int]]
) -> dict[str, int]:
    summary: dict[str, int] = {}
    start = index
    while start > 0:
        previous = messages[start - 1]
        current = messages[start]
        if previous.role != "assistant" or previous.context_index != current.context_index:
            break
        start -= 1

    for message_index in range(start, index + 1):
        for key, value in per_message.get(message_index, {}).items():
            summary[key] = summary.get(key, 0) + value
    return summary


def compact_token_value(value: int) -> str:
    if value >= 1_000_000:
        formatted = f"{value / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return f"{formatted}M"
    if value >= 1_000:
        formatted = f"{value / 1_000:.2f}".rstrip("0").rstrip(".")
        return f"{formatted}K"
    return f"{value:,}"


def output_token_total(summary: dict[str, int]) -> Optional[int]:
    output = summary.get("output_tokens")
    reasoning = summary.get("reasoning_output_tokens")
    if type(output) is not int and type(reasoning) is not int:
        return None
    return (output if type(output) is int else 0) + (
        reasoning if type(reasoning) is int else 0
    )


def cache_hit_rate(summary: dict[str, int]) -> Optional[str]:
    input_tokens = summary.get("input_tokens")
    cached_tokens = summary.get("cached_input_tokens")
    if type(input_tokens) is not int or type(cached_tokens) is not int or input_tokens <= 0:
        return None
    return f"{cached_tokens / input_tokens * 100:.2f}%"


def format_group_usage(summary: dict[str, int]) -> Optional[list[str]]:
    lines: list[str] = []
    input_tokens = summary.get("input_tokens")
    if type(input_tokens) is int:
        lines.append(f"Input : {compact_token_value(input_tokens)}")

    hit_rate = cache_hit_rate(summary)
    if hit_rate is not None:
        lines.append(f"Cache : {hit_rate}")

    output_total = output_token_total(summary)
    if output_total is not None:
        lines.append(f"Output : {compact_token_value(output_total)}")

    return lines or None


def latest_total_usage(token_counts: list[TokenCount]) -> Optional[dict[str, int]]:
    latest: Optional[dict[str, int]] = None
    for token_count in token_counts:
        usage = token_count.info.get("total_token_usage")
        if isinstance(usage, dict):
            latest = {
                key: value
                for _, key in TOKEN_USAGE_FIELDS
                if type(value := usage.get(key)) is int
            }
    return latest


def format_total_usage(usage: Optional[dict[str, int]]) -> Optional[list[str]]:
    if not usage:
        return None
    lines: list[str] = []
    input_tokens = usage.get("input_tokens")
    if type(input_tokens) is int:
        lines.append(f"Input : {compact_token_value(input_tokens)}")

    hit_rate = cache_hit_rate(usage)
    if hit_rate is not None:
        lines.append(f"Cache : {hit_rate}")

    output_total = output_token_total(usage)
    if output_total is not None:
        lines.append(f"Output : {compact_token_value(output_total)}")

    reasoning = usage.get("reasoning_output_tokens")
    if type(reasoning) is int:
        lines.append(f"Reasoning : {compact_token_value(reasoning)}")

    total_tokens = usage.get("total_tokens")
    if type(total_tokens) is int:
        lines.append(f"Total : {compact_token_value(total_tokens)}")

    return lines or None


def render_markdown(
    messages: list[Message],
    thread_id: str,
    source: Path,
    turn_contexts: list[TurnContext],
    token_counts: list[TokenCount],
) -> str:
    per_message_usage = usage_by_message(messages, token_counts)
    lines = [
        "# Codex 对话",
        "",
        f"> 会话 ID：`{thread_id}`",
        f"> 来源：`{source.name}`",
    ]
    total_usage = format_total_usage(latest_total_usage(token_counts))
    if total_usage is not None:
        lines.extend(["", "> 总对话 Token"])
        lines.extend([f"> {summary_line}" for summary_line in total_usage])
    lines.append("")
    user_index = 0
    assistant_index = 0
    pending_user_time: Optional[dt.datetime] = None
    pending_subagent_notifications: list[Message] = []
    pending_subagent_time: Optional[dt.datetime] = None

    index = 0
    while index < len(messages):
        message = messages[index]
        if message.role == "subagent":
            pending_subagent_notifications.append(message)
            pending_subagent_time = message.timestamp
            index += 1
            continue

        if message.role == "user":
            user_index += 1
            labels = [format_timestamp(message.timestamp)]

            fence = code_fence_for(message.text)
            lines.extend(
                [
                    f"## 用户 {user_index:02d}",
                    "",
                ]
            )
            lines.extend(
                [
                    "> " + " · ".join(labels),
                    "",
                    f"{fence}text",
                    message.text,
                    fence,
                    "",
                ]
            )
            pending_user_time = message.timestamp
            index += 1
            continue

        group_end = index
        while (
            group_end + 1 < len(messages)
            and messages[group_end + 1].role == "assistant"
            and messages[group_end + 1].context_index == message.context_index
        ):
            group_end += 1

        assistant_index += 1
        lines.extend(
            [
                f"## 助手 {assistant_index:02d}",
                "",
            ]
        )
        final_message = messages[group_end]
        labels = [format_timestamp(final_message.timestamp)]
        response_start_time = pending_user_time or pending_subagent_time
        if response_start_time is not None and final_message.timestamp is not None:
            elapsed = max(0.0, (final_message.timestamp - response_start_time).total_seconds())
            labels.append(format_duration(elapsed))
        context = (
            turn_contexts[final_message.context_index]
            if final_message.context_index is not None
            and final_message.context_index < len(turn_contexts)
            else None
        )
        if context is not None:
            model = str(context.model).strip() if context.model is not None else ""
            effort = str(context.effort).strip() if context.effort is not None else ""
            if model:
                labels.append(f"{model}({effort})" if effort else model)
        token_summary = format_group_usage(
            group_usage(messages, group_end, per_message_usage)
        )
        if token_summary is not None:
            labels.extend(token_summary)
        lines.append("> " + " · ".join(labels))
        lines.append("")

        if pending_subagent_notifications:
            notification_text = "\n\n".join(
                notification.text for notification in pending_subagent_notifications
            )
            fence = code_fence_for(notification_text)
            lines.extend([f"{fence}text", notification_text, fence, ""])
            pending_subagent_notifications.clear()
            pending_subagent_time = None

        for group_index in range(index, group_end + 1):
            group_message = messages[group_index]
            fence = code_fence_for(group_message.text)
            lines.extend([f"{fence}text", group_message.text, fence, ""])
            if group_index < group_end:
                lines.extend(["---", ""])

        pending_user_time = None
        index = group_end + 1

    return "\n".join(lines).rstrip() + "\n"


def open_file(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export the current Codex thread to Markdown.")
    parser.add_argument("--session", type=Path, help="Explicit JSONL session file to export.")
    parser.add_argument("--output", type=Path, help="Markdown output path.")
    parser.add_argument(
        "--topic",
        help="AI 根据首条用户消息概括的主题词条；默认文件名时必须提供。",
    )
    parser.add_argument("--open", action="store_true", help="Open the generated Markdown file.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    home = codex_home()
    thread_id = os.environ.get("CODEX_THREAD_ID")

    try:
        session_path, resolved_thread_id = resolve_session(args.session, home, thread_id)
        messages, turn_contexts, token_counts, malformed_lines = collect_session_data(session_path)
        if not messages:
            raise RuntimeError(f"No user/assistant messages found in {session_path}")
        if args.output is None and not args.topic:
            raise RuntimeError(
                "默认导出需要 --topic：请先由当前模型根据首条用户消息概括主题词条。"
            )

        output_path = (
            args.output.expanduser().resolve()
            if args.output
            else home / "exports" / default_output_filename(messages, args.topic)
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            render_markdown(
                messages,
                resolved_thread_id,
                session_path,
                turn_contexts,
                token_counts,
            ),
            encoding="utf-8",
            newline="\n",
        )
    except (FileNotFoundError, OSError, RuntimeError) as error:
        print(f"Export failed: {error}", file=sys.stderr)
        return 1

    print(f"Exported {len(messages)} messages to {output_path}")
    print(f"Source session: {session_path}")
    if malformed_lines:
        print(f"Skipped malformed JSONL lines: {malformed_lines}", file=sys.stderr)
    if args.open:
        open_file(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
