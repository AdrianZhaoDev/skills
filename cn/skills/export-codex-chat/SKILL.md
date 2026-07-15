---
name: export-codex-chat
description: 将当前 Codex 线程导出为 UTF-8 Markdown 对话记录，清晰区分用户消息和 AI 回复，合并连续 AI 回复，记录时间与回复时长，并在有数据时显示模型和估算 token 消耗。排除命令、工具调用、推理和状态记录。用户要求保存、导出、归档或转换当前 Codex 对话时使用。
---

# 导出当前 Codex 线程

使用随附 Python 脚本导出触发此技能的线程：

```powershell
py -3 "<repository-root>\skills\export-codex-chat\scripts\export_current_thread.py" --topic "<当前模型概括的主题词条>"
```

执行前先检查目标机器是否有 Python 3.9+（`py -3` 或 `python`）。如果没有可用 Python 环境，立即报错“未检测到可用的 Python 3.9+，请先安装 Python 后重试”并终止，不进入导出流程。先由当前模型阅读本线程第一条可见用户消息，概括一个简短、准确的中文主题词条（建议 2 至 12 个字），再将结果填入 `--topic`。不要用关键词拼接或照抄首句；Python 脚本不负责主题总结，只负责清理文件名和追加时间。将 `<repository-root>` 替换为克隆仓库的根目录。脚本通过 `CODEX_THREAD_ID` 和会话中的 `session_meta` 记录选择当前线程。存在线程 ID 时，不要仅按文件修改时间猜测最新 rollout 文件。

## AI 与脚本分工

- 当前 AI：识别用户要求是否是导出当前线程；阅读首条可见用户消息并概括 `--topic`；用户明确要求历史会话时选择 `--session`；需要时选择 `--output` 或 `--open`。
- Python 脚本：读取当前 JSONL；过滤自动注入的 AGENTS/environment_context；识别并合并 subagent_notification；合并连续助手消息；读取模型、推理等级和 Token 记录；生成 UTF-8 Markdown。除文件名安全清理外，不做主题语义推断。

## 输出

- 默认写入 `$CODEX_HOME/exports/<AI概括的主题词条>_<MMDDHHmm>.md`，例如 `子智能体设置_07150912.md`。
- 主题词条必须由当前模型根据首条用户消息概括；脚本不做主题推断，只清理非法文件名字符并限制长度。首条消息没有时间时使用 `00000000`，不伪造时间。
- 使用无 BOM 的 UTF-8，确保中文在不同编辑器中正常显示。
- 外层标题使用紧凑编号：`用户 01`、`助手 01` 等。
- 大纲标题只保留紧凑编号：`用户 01`、`助手 01` 等，不追加消息预览。
- 每条消息正文放在 `text` 代码围栏中，避免正文 Markdown 改变外层大纲。
- 连续的 AI 消息合并到一个标题下，消息正文之间使用 `---` 分隔。
- 助手组标题下先显示最后一条回复的时间、从用户消息到组末尾的回复时长、模型和消耗，再显示回复正文；不显示任何间隔时长。
- 只读取 `response_item` 中 `role = user` 或 `role = assistant` 的消息。
- 忽略首条用户槽位中自动注入的 `# AGENTS.md instructions`、`<INSTRUCTIONS>...</INSTRUCTIONS>` 和 `<environment_context>...</environment_context>`；也忽略独立的环境上下文记录。只有首条且同时具备这些自动注入标记的消息会被过滤，避免误删后续用户内容。
- 将正文被 `<subagent_notification>` 包裹的记录识别为子代理返回，不计入用户消息；提取其中 `status.completed`（或失败信息），合并为一个 `text` 代码块，放在对应助手组状态栏之后、普通助手回复正文之前。
- 每个连续 AI 组只在组状态栏显示模型和估算 token 消耗。
- 组末尾将时间、回复时长、模型和消耗横向显示在同一行，中间使用 `·` 分隔；消耗包括 `Input`、`Cache` 命中率和 `Output`，其中 `Output` 等于输出加推理输出，大数使用 `K` 或 `M` 的紧凑单位。
- 文档顶部来源之后将总对话的 `Input`、`Cache`、`Output`、`Reasoning`、`Total` 汇总按行竖向显示。
- 模型和推理等级直接读取该组的 `turn_context` 记录；若同时有 `model` 与 `effort`，显示为 `模型(等级)`，字段不存在时不显示，不做推断。
- token 消耗按 JSONL 顺序，将每条 `token_count` 归并到同一轮中它前面的最新可见 AI 消息，再累加 `last_token_usage.total_tokens`；这是组级估算，不代表单条消息的精确用量。字段不存在时不显示。
- 不把完整的 `token_count` 原始记录或原始记录数量写入 Markdown。
- 排除开发者提示词、系统提示词、推理记录、自定义工具调用、函数调用、命令输出及其他事件状态记录。
- 不修改或删除源 JSONL 会话文件。

## 选项

只有用户明确要求导出历史会话时才使用 `--session PATH`。使用 `--output PATH` 指定 Markdown 输出路径，使用 `--open` 在导出后打开文件：

```powershell
py -3 "<skill-directory>\scripts\export_current_thread.py" --session "C:\path\rollout-...jsonl" --topic "<当前模型概括的主题词条>" --output "C:\path\chat.md" --open
```

如果没有 `CODEX_THREAD_ID`，并且没有提供 `--session`，应明确报错并停止，不要猜测会话文件。
