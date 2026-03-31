# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AchenCode is a modular AI coding agent CLI tool built on OpenAI-compatible APIs. It follows a **ReAct (Reason + Act) pattern** with a tool-calling loop. The project is written in Chinese (comments, prompts, user-facing text). It is a learning project — code readability is the top priority.

## Commands

```bash
# Install dependencies
uv sync

# Run the agent interactively
PYTHONPATH=. python main.py
PYTHONPATH=. python main.py --provider zhipu --model glm-4.7
# Resume a previous session (interactive picker)
PYTHONPATH=. python main.py   → type /resume at the prompt

# Run tests (must use uv run)
uv run pytest tests/ -v

# Run a single test file
uv run pytest tests/test_bash_tool.py -v

# Run a specific test by name
uv run pytest tests/test_bash_tool.py::test_execute_simple_command -v

# Run tests matching a keyword
uv run pytest tests/ -k "bash" -v

# Coverage report
uv run pytest tests/ --cov=core --cov=tools --cov-report=term-missing
```

## Architecture

### ReAct Loop (core pattern)

The main agent (`agents/achen_code.py`) uses a **subclass-override pattern** for UI: `_react_loop` calls `self._console(event_dict)` at 4 output points. `main.py` creates `RichAchenCode(AchenCode)` subclass that overrides `_console()` with Rich rendering. The base class `_console()` is a no-op.

1. Build `messages` from system prompt + conversation history (with **micro-compact**: old tool messages replaced by placeholders, keeping last 3)
2. Call LLM with `invoke_raw()` (returns raw response with `tool_calls`)
3. Check **auto-compact**: if estimated tokens exceed `context_window * compression_threshold`, generate LLM summary and replace all history
4. If tool_calls present: execute each tool, call `_console({"type": "tool", ...})`, append results to history, loop
5. If no tool_calls: call `_console({"type": "response", "text": ...})`, return final text

`_console` event types: `step` (step start), `tool` (tool success), `error` (tool failure), `response` (final answer).

Messages accumulate naturally in `HistoryManager` — each step appends user/assistant/tool messages.

A **nag mechanism** injects a reminder after 3 consecutive steps without `todo_write` update when pending todos exist.

### Module Relationships

```
main.py                          # CLI entry point, RichAchenCode subclass, inline slash commands (if/elif)
  ├─ ui/                          # Terminal UI (Rich + Gruvbox Dark theme)
  │    ├─ console.py              # Rich Console singleton
  │    ├─ components.py           # All render functions (step_line, tool_panel, response_panel, status_bar)
  │    ├─ theme.py                # GRUVBOX_DARK Theme + TOOL_BORDER_COLORS + TOOL_ICONS
  │    └─ formatter.py            # Tool result summary extraction (10 formatters)
  ├─ cli/
  │    └─ session_utils.py        # generate_session_id(), switch_session(), switch_to_new_session()
  ├─ session/
  │    ├─ transcript.py           # JSONL conversation persistence (per-session, via on_append callback)
  │    └─ transcript_reader.py    # Read/format session JSONL for /resume command
  └─ agents/achen_code.py         # Main agent (AchenCode) with _console() output hooks
       ├─ core/agent.py           # Abstract Agent base class (name, llm, history basics)
       ├─ core/llm.py             # HelloAgentsLLM - OpenAI-compatible client
       ├─ core/config.py          # Pydantic Config from env vars
       ├─ core/exceptions.py      # Exception hierarchy (HelloAgentsException → LLM/Config/Tool/Agent)
       ├─ core/env.py             # load_env() / getenv() helpers
       ├─ core/context_engine/
       │    ├─ context_builder.py    # Assembles messages: system + CODE_LAW (L2) + tool descriptions + history
       │    ├─ history_manager.py    # Message list, micro-compact view, auto-compact, on_append callback
       │    └─ summary_compressor.py # LLM-based conversation summarization with timeout
       ├─ core/skills/
       │    └─ skill_loader.py     # Two-layer skill loading (metadata → body on demand)
       └─ tools/
            ├─ base.py            # Tool ABC, ToolParameter, ToolResult, ToolStatus, ErrorCode
            ├─ registry.py        # ToolRegistry (register, get, get_openai_tools)
            └─ builtin/           # 10 built-in tools
                 ├─ bash.py       # Shell execution (blocks destructive commands)
                 ├─ read_file.py  # File reading
                 ├─ write_file.py # File writing
                 ├─ edit_file.py  # Text replacement editing
                 ├─ list_files.py # Directory browsing (pagination, ignore patterns)
                 ├─ glob.py       # File name search (glob patterns, circuit breaker)
                 ├─ grep.py       # File content search (rg priority, Python fallback)
                 ├─ task.py       # Subagent delegation (4 types, unified tool set)
                 ├─ todo_write.py # Task list management with nag reminders
                 └─ skill.py      # Skill content loading (Layer 2 of two-layer system)
```

### Key Design Decisions

- **Tool responses**: All tools return `ToolResult` objects (fields: `status`, `text`, `error`). The agent wraps them in a standard JSON envelope: `{"status": "success|error", "data": {...ToolResult fields...}, "error": {...}}`.
- **Subclass-override UI**: `AchenCode._console(event_dict)` is a no-op hook called at 4 points in `_react_loop`. `main.py` defines `RichAchenCode(AchenCode)` that overrides `_console()` with Rich rendering. Agent has zero UI knowledge.
- **Message format**: `core/message.py` defines a Pydantic `Message` model with `to_dict()` producing OpenAI-compatible dicts. Roles include `user`, `assistant`, `tool`, `system`, `summary`. Tool calls from the LLM SDK (pydantic models) are stored in `Message.metadata["tool_calls"]` and passed through directly. `tool_call_id` (string) links assistant tool_calls to tool-role responses — LLM requires this pairing to match.
- **Exception hierarchy**: `core/exceptions.py` defines `HelloAgentsException` (base) with 4 subclasses: `LLMException`, `ConfigException`, `ToolException`, `AgentException`.
- **Subagent system**: `TaskTool` spawns isolated subagents with fresh message lists. Four types (general/explore/summary/plan) share a unified tool set: `list_files`, `glob`, `grep`, `read_file`, `bash`. Subagents cannot write files, use skills, nest tasks, or track todos.
- **Skill system (two-layer)**: `SkillLoader` scans `skills/*/**/SKILL.md`. Layer 1: skill name+description list injected into `load_skill` tool description (via `{{available_skills}}` placeholder in `skill_prompt.py`) so LLM knows what's available. Layer 2: `SkillTool` loads full skill body on demand, appends arguments to body end as `ARGUMENTS: xxx`, wraps in XML tags. ContextBuilder receives a plain `skills_prompt: str` string (decoupled from SkillLoader).
- **CODE_LAW (L2 injection)**: `ContextBuilder._load_code_law()` loads `{project_root}/CODE_LAW.md` with mtime-based caching. Injected as a `system` message between L1 (system prompt) and L3 (history). Not stored in HistoryManager — loaded fresh from disk each `build_messages()` call. Generated via `/init` slash command which reuses the ReAct loop.
- **Tool registration**: Tools are registered in `AchenCode._register_builtin_tools()` which creates a `ToolRegistry`. `registry.get_openai_tools()` produces the schema list for LLM function calling.
- **Prompt system**: Prompts live in `prompts/agents_prompts/` and `prompts/tools_prompts/` as Python string constants, loaded by `ContextBuilder`.
- **LLM providers**: `HelloAgentsLLM` auto-detects provider from env vars or API key format. Supports zhipu, deepseek, openai, qwen, kimi, ollama, vllm, siliconflow, and others. Provider-specific compatibility handled in `_apply_provider_compat()`.
- **Context compression (two-layer)**: **Micro-compact** is a non-destructive view — `to_messages(compact_tool_keep=N)` returns old tool message contents replaced by `[Previous: used {tool_name}]` placeholders without mutating `_messages`. **Auto-compact** triggers when `estimate_tokens()` exceeds `context_window * compression_threshold`; `SummaryCompressor` calls LLM via `ThreadPoolExecutor` with configurable timeout to produce a summary, then `auto_compact()` replaces all history with a summary+continuation message pair.
- **Conversation persistence**: `main.py` creates a `TranscriptWriter` that appends every message to `memory/session/{id}/messages.jsonl` via `on_append` callback. This is application-layer concern (not agent core). Transcript survives auto-compact since micro-compact is non-destructive. `TranscriptReader` reads JSONL back for session resume via `/resume` command. SDK objects (pydantic models from tool_calls) are serialized via `_safe_serialize()` which calls `model_dump()` / `dict()` / `vars()` as fallback. `Message.to_dict()` flattens `metadata["tool_call_id"]` and `metadata["tool_calls"]` to top-level JSONL fields; `read_messages()` reconstructs them back into `metadata`.
- **Slash commands**: Implemented as inline `if/elif` in `main.py`'s while loop (MyCodeAgent pattern). Commands: help, init, status, skills, compact, clear, rollback, resume, quit. Session switching uses `cli/session_utils.py` helpers.

### Adding a New Tool

1. Create `tools/builtin/your_tool.py` inheriting `Tool` (from `tools/base.py`)
2. Implement `run(parameters: Dict[str, Any]) -> str` and `get_parameters() -> List[ToolParameter]`
3. Add a prompt file in `prompts/tools_prompts/your_tool_prompt.py`
4. Register in `agents/achen_code.py` → `_register_builtin_tools()`
5. Add a formatter in `ui/formatter.py` — **param names in `tool_input.get(...)` must match the tool's `run()` parameter names** (e.g., `path` not `file_path`). Add to `_FORMATTERS` dict.
6. Add tests in `tests/test_your_tool.py`

### Adding a New Skill

1. Create `skills/<skill-name>/SKILL.md` with YAML frontmatter:
   ```markdown
   ---
   name: skill-name
   description: Brief description for LLM
   ---

   # Full skill instructions
   ```
2. The skill is auto-discovered at startup and appears in the `load_skill` tool description's skill list
3. LLM loads the full content on demand via the `load_skill` tool

### Configuration

All config via `.env` file or environment variables:
- `LLM_PROVIDER` / `LLM_MODEL_ID` / `LLM_API_KEY` / `LLM_BASE_URL` — LLM connection
- `MAX_TOKENS` — max tokens per LLM response (default: None, uses model default)
- `LIGHT_LLM_PROVIDER` / `LIGHT_LLM_MODEL_ID` / `LIGHT_LLM_API_KEY` / `LIGHT_LLM_BASE_URL` — lightweight model for subagents (defined in `.env`, not yet wired in `config.py`)
- `MAX_STEPS` (default: 50) — ReAct loop limit
- `TEMPERATURE` (default: 0.7)
- `DEBUG` / `LOG_LEVEL` — debug mode and logging level
- `SHOW_REACT_STEPS` / `SHOW_PROGRESS` (default: true) — UI display toggles
- `CONTEXT_WINDOW` (class default: 202000, env fallback: 128000) — LLM context window size
- `COMPRESSION_THRESHOLD` (default: 0.8) — auto-compact trigger ratio
- `MIN_RETAIN_ROUNDS` (default: 10) — minimum rounds to retain after compression
- `SUMMARY_TIMEOUT` (default: 120) — summarization timeout in seconds
- `ENABLE_AGENT_TEAMS` (default: false), `AGENT_TEAMS_STORE_DIR`, `AGENT_TASKS_STORE_DIR` — reserved for future agent teams feature (see `core/team_engine/`)

## Conventions

- Python 3.10+, type annotations on all function signatures
- `pytest` for testing, fixtures in `tests/conftest.py`, helpers in `tests/utils/test_helpers.py`
- Tools receive `project_root` via constructor injection (framework-managed, not self-resolved)
- Use `logging` module, not `print()` (except in `main.py` CLI output)
- Flat package structure — imports use `from core.xxx import Yyy` (no `achencode.` prefix)
- `Skill` dataclass is immutable (`frozen=True`)
- Exception hierarchy rooted at `HelloAgentsException` in `core/exceptions.py`
