# Terminal UI v3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Rich terminal UI to AchenCode using MyCodeAgent's subclass-override pattern.

**Architecture:** AchenCode._react_loop adds `self._console(event_dict)` output hooks. main.py creates RichAchenCode subclass that overrides _console() with Rich rendering. Slash commands move from cli/ registry to inline if/elif in main.py.

**Tech Stack:** Python 3.10+, Rich 13+, prompt_toolkit 3+

---

### Task 1: ui/theme.py — Gruvbox Dark Theme

**Files:**
- Create: `ui/__init__.py`
- Create: `ui/theme.py`
- Test: `tests/test_ui_theme.py`

- [ ] **Step 1: Create ui/__init__.py**

```python
"""终端 UI 模块"""
```

- [ ] **Step 2: Create ui/theme.py**

```python
"""Gruvbox Dark 主题定义"""

from rich.theme import Theme

GRUVBOX_DARK = Theme({
    "info": "#83a598",
    "warning": "#fabd2f",
    "error": "#fb4934",
    "success": "#b8bb26",
    "user": "#fbf1c7",
    "agent": "#d3869b",
    "dim": "#665c54",
    "border": "#504945",
    "panel_bg": "#3c3836",
    "bg": "#282828",
    "fg": "#ebdbb2",
})

TOOL_BORDER_COLORS = {
    "read_file": "#458588",
    "list_files": "#458588",
    "edit_file": "#fabd2f",
    "write_file": "#fabd2f",
    "bash": "#83a598",
    "glob": "#83a598",
    "grep": "#83a598",
    "task": "#d3869b",
    "todo_write": "#d3869b",
    "skill": "#d3869b",
}

TOOL_ICONS = {
    "read_file": "📖",
    "list_files": "📁",
    "edit_file": "✏️",
    "write_file": "📝",
    "bash": "💻",
    "glob": "🔍",
    "grep": "🔎",
    "task": "📋",
    "todo_write": "📋",
    "skill": "🎯",
}

PROGRESS_GREEN = "#b8bb26"
PROGRESS_YELLOW = "#fabd2f"
PROGRESS_RED = "#fb4934"
```

- [ ] **Step 3: Write test**

```python
"""ui/theme.py 测试"""

from ui.theme import (
    GRUVBOX_DARK, TOOL_BORDER_COLORS, TOOL_ICONS,
    PROGRESS_GREEN, PROGRESS_YELLOW, PROGRESS_RED,
)


def test_theme_has_styles():
    assert "fg" in GRUVBOX_DARK.styles
    assert "bg" in GRUVBOX_DARK.styles
    assert "info" in GRUVBOX_DARK.styles


def test_tool_border_colors_covers_all_tools():
    for tool in ["read_file", "list_files", "edit_file", "write_file",
                  "bash", "glob", "grep", "task", "todo_write", "skill"]:
        assert tool in TOOL_BORDER_COLORS


def test_tool_icons_covers_all_tools():
    for tool in ["read_file", "list_files", "edit_file", "write_file",
                  "bash", "glob", "grep", "task", "todo_write", "skill"]:
        assert tool in TOOL_ICONS


def test_progress_colors():
    assert PROGRESS_GREEN == "#b8bb26"
    assert PROGRESS_YELLOW == "#fabd2f"
    assert PROGRESS_RED == "#fb4934"
```

- [ ] **Step 4: Run test**

```bash
pytest tests/test_ui_theme.py -v
```

- [ ] **Step 5: Commit**

```bash
git add ui/ tests/test_ui_theme.py
git commit -m "feat: add ui module with Gruvbox Dark theme"
```

---

### Task 2: ui/console.py — Rich Console Instance

**Files:**
- Create: `ui/console.py`
- Test: `tests/test_ui_console.py`

- [ ] **Step 1: Create ui/console.py**

```python
"""Rich Console 实例"""

from rich.console import Console
from ui.theme import GRUVBOX_DARK

console = Console(
    theme=GRUVBOX_DARK,
    force_terminal=True,
    legacy_windows=False,
)


def get_console() -> Console:
    """获取全局 Console 实例"""
    return console
```

- [ ] **Step 2: Write test**

```python
"""ui/console.py 测试"""

from ui.console import get_console


def test_get_console_returns_console():
    from rich.console import Console
    c = get_console()
    assert isinstance(c, Console)


def test_get_console_has_theme():
    c = get_console()
    assert c.theme is not None
    assert "fg" in c.theme.styles
```

- [ ] **Step 3: Run test**

```bash
pytest tests/test_ui_console.py -v
```

- [ ] **Step 4: Commit**

```bash
git add ui/console.py tests/test_ui_console.py
git commit -m "feat: add Rich Console instance with Gruvbox Dark theme"
```

---

### Task 3: ui/formatter.py — Tool Result Summary Extraction

**Files:**
- Create: `ui/formatter.py`
- Test: `tests/test_ui_formatter.py`

- [ ] **Step 1: Create ui/formatter.py**

```python
"""工具结果摘要提取"""

import json


def _truncate(text: str, max_len: int = 80) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size}B"
    return f"{size / 1024:.1f}KB"


def format_summary(tool_name: str, tool_input: dict, result: str) -> str:
    try:
        data = json.loads(result) if isinstance(result, str) else result
    except (json.JSONDecodeError, TypeError):
        return _truncate(str(result))

    handler = _FORMATTERS.get(tool_name)
    if handler:
        return handler(tool_input, data)

    text = str(data) if not isinstance(data, str) else data
    return _truncate(text)


def _format_read_file(tool_input: dict, data: dict) -> str:
    file_path = tool_input.get("file_path", "?")
    inner = data.get("data", {})
    text = inner.get("text", "") if isinstance(inner, dict) else str(inner)
    lines = text.count("\n") + 1 if text else 0
    size = len(text.encode("utf-8"))
    return f"{file_path} → {lines} lines, {_format_bytes(size)}"


def _format_write_file(tool_input: dict, data: dict) -> str:
    file_path = tool_input.get("file_path", "?")
    inner = data.get("data", {})
    text = inner.get("content", "") if isinstance(inner, dict) else ""
    lines = text.count("\n") + 1 if text else 0
    return f"{file_path} → {lines} lines written"


def _format_edit_file(tool_input: dict, data: dict) -> str:
    file_path = tool_input.get("file_path", "?")
    return f"{file_path} → edited"


def _format_bash(tool_input: dict, data: dict) -> str:
    command = tool_input.get("command", "?")
    inner = data.get("data", {})
    status = data.get("status", "")
    if status == "error":
        err = data.get("error", {})
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
        return f"{command} → exit error: {_truncate(msg, 50)}"
    text = inner.get("text", "") if isinstance(inner, dict) else str(inner)
    last_lines = text.strip().split("\n")[-3:] if text.strip() else []
    return f"{command} → {'; '.join(last_lines)}"


def _format_list_files(tool_input: dict, data: dict) -> str:
    dir_path = tool_input.get("dir_path", ".")
    inner = data.get("data", {})
    items = inner.get("items", []) if isinstance(inner, dict) else []
    return f"{dir_path} → {len(items)} items"


def _format_glob(tool_input: dict, data: dict) -> str:
    pattern = tool_input.get("pattern", "?")
    inner = data.get("data", {})
    matches = inner.get("files", []) if isinstance(inner, dict) else []
    return f'"{pattern}" → {len(matches)} matches'


def _format_grep(tool_input: dict, data: dict) -> str:
    pattern = tool_input.get("pattern", "?")
    inner = data.get("data", {})
    count = inner.get("match_count", 0) if isinstance(inner, dict) else 0
    return f'"{pattern}" → {count} matches'


def _format_task(tool_input: dict, data: dict) -> str:
    task_type = tool_input.get("task_type", "general")
    inner = data.get("data", {})
    steps = inner.get("steps", 0) if isinstance(inner, dict) else 0
    return f"{task_type} → {steps} steps"


def _format_todo_write(tool_input: dict, data: dict) -> str:
    inner = data.get("data", {})
    action = inner.get("action", "?") if isinstance(inner, dict) else "?"
    return f"todo {action}"


def _format_skill(tool_input: dict, data: dict) -> str:
    skill_name = tool_input.get("skill_name", "?")
    inner = data.get("data", {})
    content = inner.get("content", "") if isinstance(inner, dict) else ""
    size = len(content.encode("utf-8")) if content else 0
    return f"{skill_name} → {_format_bytes(size)}"


_FORMATTERS = {
    "read_file": _format_read_file,
    "write_file": _format_write_file,
    "edit_file": _format_edit_file,
    "bash": _format_bash,
    "list_files": _format_list_files,
    "glob": _format_glob,
    "grep": _format_grep,
    "task": _format_task,
    "todo_write": _format_todo_write,
    "skill": _format_skill,
}
```

- [ ] **Step 2: Write test**

```python
"""ui/formatter.py 测试"""

import json
from ui.formatter import format_summary


def _result(data: dict) -> str:
    return json.dumps({"status": "success", "data": data}, ensure_ascii=False)


def _error_result(msg: str) -> str:
    return json.dumps({"status": "error", "error": {"message": msg}, "data": {}}, ensure_ascii=False)


def test_format_read_file():
    text = "line1\nline2\nline3"
    summary = format_summary("read_file", {"file_path": "tools/base.py"}, _result({"text": text}))
    assert "tools/base.py" in summary
    assert "3 lines" in summary


def test_format_write_file():
    summary = format_summary("write_file", {"file_path": "new.py"}, _result({"content": "a\nb\nc\nd\ne"}))
    assert "new.py" in summary
    assert "5 lines written" in summary


def test_format_edit_file():
    summary = format_summary("edit_file", {"file_path": "x.py"}, _result({"text": "ok"}))
    assert "x.py" in summary
    assert "edited" in summary


def test_format_bash_success():
    summary = format_summary("bash", {"command": "pytest"}, _result({"text": "line1\npassed 3 tests"}))
    assert "pytest" in summary
    assert "passed 3 tests" in summary


def test_format_bash_error():
    summary = format_summary("bash", {"command": "ls /x"}, _error_result("file not found"))
    assert "exit error" in summary


def test_format_list_files():
    summary = format_summary("list_files", {"dir_path": "tools/"}, _result({"items": [{"name": "a.py"}]}))
    assert "2 items" in summary


def test_format_glob():
    summary = format_summary("glob", {"pattern": "*.py"}, _result({"files": ["a.py", "b.py", "c.py"]}))
    assert "3 matches" in summary


def test_format_grep():
    summary = format_summary("grep", {"pattern": "X"}, _result({"match_count": 5}))
    assert "5 matches" in summary


def test_format_task():
    summary = format_summary("task", {"task_type": "explore"}, _result({"steps": 8}))
    assert "explore" in summary
    assert "8 steps" in summary


def test_format_todo_write():
    summary = format_summary("todo_write", {"action": "add"}, _result({"action": "added 3 tasks"}))
    assert "added 3 tasks" in summary


def test_format_skill():
    content = "x" * 2048
    summary = format_summary("skill", {"skill_name": "code-review"}, _result({"content": content}))
    assert "code-review" in summary
    assert "KB" in summary


def test_format_unknown_tool():
    summary = format_summary("unknown", {}, _result({"text": "result data here"}))
    assert len(summary) <= 83


def test_format_invalid_json():
    summary = format_summary("read", {}, "not json")
    assert "not json" in summary


def test_truncate():
    from ui.formatter import _truncate
    assert _truncate("short", 80) == "short"
    assert len(_truncate("a" * 100, 80)) == 80
    assert _truncate("a" * 100, 80).endswith("...")


def test_format_bytes():
    from ui.formatter import _format_bytes
    assert _format_bytes(500) == "500B"
    assert _format_bytes(1500) == "1.5KB"
```

- [ ] **Step 3: Run test**

```bash
pytest tests/test_ui_formatter.py -v
```

- [ ] **Step 4: Commit**

```bash
git add ui/formatter.py tests/test_ui_formatter.py
git commit -m "feat: add tool result summary formatter"
```

---

### Task 4: ui/components.py — All Render Functions

**Files:**
- Create: `ui/components.py`
- Test: `tests/test_ui_components.py`

- [ ] **Step 1: Create ui/components.py**

```python
"""UI 渲染组件"""

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.text import Text
from rich.table import Table

from ui.theme import TOOL_BORDER_COLORS, TOOL_ICONS, PROGRESS_GREEN, PROGRESS_YELLOW, PROGRESS_RED


def _get_console() -> Console:
    from ui.console import get_console
    return get_console()


def _get_progress_color(pct: float) -> str:
    if pct < 0.5:
        return PROGRESS_GREEN
    elif pct < 0.8:
        return PROGRESS_YELLOW
    return PROGRESS_RED


def render_banner(model: str, provider: str, project: str, session_id: str) -> None:
    console = _get_console()
    banner = Text()
    banner.append("AchenCode", style="bold fg")
    banner.append(" │ ", style="border")
    banner.append(f"{model}", style="success")
    banner.append(" │ ", style="border")
    banner.append(f"{provider}", style="info")
    banner.append(" │ ", style="border")
    banner.append(f"{project}", style="info")
    banner.append(" │ ", style="border")
    banner.append(f"session:{session_id[:8]}", style="agent")
    console.print(banner)
    console.print()


def render_step_line(step: int, max_steps: int) -> None:
    console = _get_console()
    console.print(f"── Step {step}/{max_steps} ──", style="dim")


def render_tool_panel(tool_name: str, summary: str, duration: float = 0.0) -> None:
    console = _get_console()
    border_color = TOOL_BORDER_COLORS.get(tool_name, "fg")
    console.print(Panel(
        Text(summary, style="fg"),
        border_style=border_color,
        padding=(0, 1),
        expand=False,
    ))


def render_response_panel(markdown_text: str) -> None:
    console = _get_console()
    md = Markdown(markdown_text)
    console.print(Panel(
        md,
        border_style="agent",
        padding=(1, 2),
        expand=False,
    ))
    console.print()


def render_error_panel(tool_name: str, error_msg: str) -> None:
    console = _get_console()
    content = Text()
    content.append(f"✗ {tool_name} ", style="error")
    content.append("执行失败\n", style="error")
    content.append(error_msg, style="dim")
    console.print(Panel(
        content,
        border_style="error",
        padding=(0, 1),
        expand=False,
    ))


def render_status_bar(stats: dict) -> None:
    console = _get_console()
    step = stats.get("step", 0)
    max_steps = stats.get("max_steps", 50)
    duration = stats.get("duration", 0.0)
    input_tokens = stats.get("input_tokens", 0)
    output_tokens = stats.get("output_tokens", 0)
    context_pct = stats.get("context_pct", 0.0)

    def fmt_tokens(n: int) -> str:
        if n >= 1000:
            return f"{n / 1000:.1f}k"
        return str(n)

    line1 = Text()
    line1.append("Step ", style="info")
    line1.append(str(step), style="fg")
    line1.append(f"/{max_steps}", style="dim")
    line1.append("                    ", style="dim")
    line1.append(f"⏱ {duration:.1f}s", style="info")

    bar_width = 30
    filled = int(bar_width * min(context_pct, 1.0))
    color = _get_progress_color(context_pct)
    bar_text = Text()
    bar_text.append("█" * filled, style=color)
    bar_text.append("░" * (bar_width - filled), style="border")

    line3 = Text()
    line3.append(f"context: {context_pct:.0%}", style="dim")
    line3.append("                ", style="dim")
    line3.append(f"↑{fmt_tokens(input_tokens)} ", style="dim")
    line3.append(f"↓{fmt_tokens(output_tokens)}", style="dim")

    console.print()
    console.print(Panel(
        Text("\n").join([line1, bar_text, line3]),
        border_style="border",
        padding=(0, 1),
        expand=False,
    ))


def render_success(message: str) -> None:
    console = _get_console()
    console.print(f"✔ {message}", style="success")


def render_failure(message: str) -> None:
    console = _get_console()
    console.print(Panel(message, border_style="error", padding=(0, 1), expand=False))


def render_help_table(entries: list) -> None:
    console = _get_console()
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("command", style="success", min_width=14)
    table.add_column("description", style="fg")
    for name, desc in entries:
        table.add_row(name, desc)
    console.print(Panel(table, title="可用命令", border_style="border", expand=False))
    console.print()


def render_status_panel(llm_provider: str, llm_model_id: str, session_id: str,
                         message_count: int, token_estimate: int) -> None:
    console = _get_console()

    def fmt_tokens(n: int) -> str:
        if n >= 1000:
            return f"{n / 1000:.1f}k"
        return str(n)

    content = Text()
    content.append("  LLM:      ", style="dim")
    content.append(f"{llm_provider}/{llm_model_id}\n", style="fg")
    content.append("  Session:  ", style="dim")
    content.append(f"{session_id}\n", style="fg")
    content.append("  Messages: ", style="dim")
    content.append(f"{message_count}\n", style="fg")
    content.append("  Tokens:   ", style="dim")
    content.append(f"~{fmt_tokens(token_estimate)}\n", style="fg")

    console.print(Panel(content, title="状态", border_style="info", expand=False))
    console.print()


def render_skills_table(skills: dict) -> None:
    console = _get_console()
    if not skills:
        console.print("没有可用的技能。", style="dim")
        return
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("name", style="success", min_width=20)
    table.add_column("description", style="fg")
    for name, skill in skills.items():
        table.add_row(name, skill.description)
    console.print(Panel(table, title="可用技能", border_style="border", expand=False))
    console.print()
```

- [ ] **Step 2: Write test**

```python
"""ui/components.py 测试"""

from io import StringIO
from rich.console import Console
from ui.components import _get_progress_color, render_step_line, render_success, render_failure


def _capture_console():
    buf = StringIO()
    return buf, Console(file=buf, force_terminal=True, legacy_windows=False)


def test_progress_color_thresholds():
    assert _get_progress_color(0.3) == "#b8bb26"
    assert _get_progress_color(0.6) == "#fabd2f"
    assert _get_progress_color(0.9) == "#fb4934"
    assert _get_progress_color(0.49) == "#b8bb26"
    assert _get_progress_color(0.50) == "#fabd2f"
    assert _get_progress_color(0.80) == "#fb4934"


def test_render_step_line():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_step_line(3, 50)
        assert "3" in buf.getvalue() and "50" in buf.getvalue()
    finally:
        comp._get_console = original


def test_render_success():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_success("done")
        assert "done" in buf.getvalue()
    finally:
        comp._get_console = original


def test_render_failure():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_failure("error happened")
        assert "error happened" in buf.getvalue()
    finally:
        comp._get_console = original
```

- [ ] **Step 3: Run test**

```bash
pytest tests/test_ui_components.py -v
```

- [ ] **Step 4: Commit**

```bash
git add ui/components.py tests/test_ui_components.py
git commit -m "feat: add UI render components (panels, banner, status bar)"
```

---

### Task 5: AchenCode — Add _console() Output Hooks

**Files:**
- Modify: `agents/achen_code.py:129-217` (add _console method + 4 output points in _react_loop)
- Test: `tests/test_console_hooks.py`

- [ ] **Step 1: Write test**

```python
"""AchenCode._console() 输出 hook 测试"""

from unittest.mock import MagicMock, patch
from agents.achen_code import AchenCode


def test_console_method_exists():
    assert hasattr(AchenCode, "_console")


def test_console_default_noop():
    """base _console 不做任何事"""
    import inspect
    sig = inspect.signature(AchenCode._console)
    # 默认实现不抛异常即可
    agent = MagicMock(spec=AchenCode)
    agent._console({"type": "step"})
    agent._console({"type": "response", "text": "hello"})


def test_react_loop_calls_console():
    """_react_loop 调用 self._console 4 次（step + response）"""
    events = []
    mock_llm = MagicMock()
    mock_llm.invoke_raw.return_value = MagicMock(
        choices=[MagicMock(message=MagicMock(content="done", tool_calls=None))]
    )
    mock_llm.provider = "test"
    mock_llm.model = "test-model"

    from core.config import Config
    config = Config(max_steps=3, temperature=0.7, context_window=128000, compression_threshold=0.8)

    with patch("core.skills.skill_loader.SkillLoader"), \
         patch("core.context_engine.summary_compressor.SummaryCompressor"):
        agent = AchenCode(name="test", llm=mock_llm, project_root="/tmp", config=config)
        agent._console = lambda e: events.append(e)
        agent.run("hello")

    types = [e["type"] for e in events]
    assert "step" in types
    assert "response" in types
    assert events[-1]["type"] == "response"


def test_react_loop_calls_console_tool_call():
    """工具调用时 _console 收到 tool 事件"""
    events = []
    import json
    mock_tool_call = MagicMock()
    mock_tool_call.id = "c1"
    mock_tool_call.function.name = "bash"
    mock_tool_call.function.arguments = json.dumps({"command": "ls"})

    responses = [
        MagicMock(choices=[MagicMock(message=MagicMock(content="", tool_calls=[mock_tool_call]))]),
        MagicMock(choices=[MagicMock(message=MagicMock(content="ok", tool_calls=None))]),
    ]
    mock_llm = MagicMock()
    mock_llm.invoke_raw.side_effect = responses
    mock_llm.provider = "test"
    mock_llm.model = "test"

    from core.config import Config
    config = Config(max_steps=10, temperature=0.7, context_window=128000, compression_threshold=0.8)

    with patch("core.skills.skill_loader.SkillLoader"), \
         patch("core.context_engine.summary_compressor.SummaryCompressor"):
        agent = AchenCode(name="test", llm=mock_llm, project_root="/tmp", config=config)
        agent._console = lambda e: events.append(e)
        agent.run("hello")

    tool_events = [e for e in events if e["type"] == "tool"]
    assert len(tool_events) == 1
    assert tool_events[0]["name"] == "bash"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_console_hooks.py -v
```

Expected: FAIL (AchenCode._console not yet added, or doesn't pass dict)

- [ ] **Step 3: Add _console() method and 4 output points to agents/achen_code.py**

Add `import time` at the top of `agents/achen_code.py` (line 4 area).

Add `_console` method after `manual_compact`:

```python
def _console(self, event: dict) -> None:
    """可被子类重写的输出 hook。默认空实现。"""
    pass
```

In `_react_loop`, add 4 output points. The exact edits:

**Output point 1: step start** (after line 145 `logger.info(...)`):

```python
logger.info(f"--- Step {step}/{self.max_steps} ---")
self._console({"type": "step", "step": step, "max_steps": self.max_steps})
```

**Output point 2: tool success** (after line 203 `logger.info(f"执行工具: {tool_name}")`, inside the for loop, need to capture observation and determine if error):

Replace lines 196-203 with:

```python
                    observation = self._execute_tool(tool_name, tool_input)

                    # UI 输出
                    tool_duration = 0.0
                    try:
                        obs_data = json.loads(observation)
                        if obs_data.get("status") == "error":
                            err_msg = obs_data.get("error", {}).get("message", "unknown")
                            self._console({"type": "error", "name": tool_name, "message": err_msg})
                        else:
                            self._console({"type": "tool", "name": tool_name, "input": tool_input, "result": observation})
                    except (json.JSONDecodeError, TypeError):
                        self._console({"type": "tool", "name": tool_name, "input": tool_input, "result": observation})
```

**Output point 3: final response** (before `return response_text` on line 215):

```python
                self.history_manager.append_assistant(
                    content=response_text,
                    metadata={"step": step}
                )
                self._console({"type": "response", "text": response_text})
                return response_text
```

**Output point 4: max steps reached** (before final return on line 217):

```python
        self._console({"type": "response", "text": "达到最大步数"})
        return "达到最大步数"
```

- [ ] **Step 4: Run test to verify it passes**

```bash
pytest tests/test_console_hooks.py -v
```

- [ ] **Step 5: Run full test suite**

```bash
pytest tests/ -v
```

- [ ] **Step 6: Commit**

```bash
git add agents/achen_code.py tests/test_console_hooks.py
git commit -m "feat: add _console() output hooks to AchenCode._react_loop"
```

---

### Task 6: main.py — RichAchenCode Subclass + Slash Commands

**Files:**
- Rewrite: `main.py`
- Delete: `cli/slash_commands.py`
- Delete: `cli/commands/` (entire directory)

- [ ] **Step 1: Delete cli/ registry and commands**

```bash
rm -rf cli/commands/
rm cli/slash_commands.py
```

> Keep `cli/session_utils.py` — it has helper functions used by slash commands in main.py.

- [ ] **Step 2: Rewrite main.py**

```python
"""AchenCode CLI 入口"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 确保能找到 .env
if (Path(PROJECT_ROOT) / ".env").exists():
    from dotenv import load_dotenv
    load_dotenv(Path(PROJECT_ROOT) / ".env")

from core.config import Config
from core.llm import HelloAgentsLLM
from core.exceptions import HelloAgentsException
from agents.achen_code import AchenCode
from session.transcript import TranscriptWriter
from datetime import datetime
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

from session.transcript_reader import read_messages, format_message_list
from cli.session_utils import generate_session_id, switch_to_new_session, switch_session

# UI
from ui.console import get_console
from ui.components import (
    render_banner, render_step_line, render_tool_panel,
    render_response_panel, render_error_panel, render_status_bar,
    render_success, render_failure, render_help_table,
    render_status_panel, render_skills_table,
)
from ui.formatter import format_summary

# 日志写入文件
log_dir = Path(PROJECT_ROOT) / "memory" / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
_log_file = log_dir / f"achencode_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(_log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stderr),
    ],
)
for handler in logging.root.handlers:
    if isinstance(handler, logging.FileHandler):
        handler.setLevel(logging.INFO)
    elif isinstance(handler, logging.StreamHandler):
        handler.setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

console = get_console()


class RichAchenCode(AchenCode):
    """带 Rich UI 的 AchenCode 子类"""

    def _console(self, event: dict) -> None:
        """重写 _console，用 Rich 渲染"""
        etype = event.get("type", "")
        if etype == "step":
            render_step_line(event["step"], event["max_steps"])
        elif etype == "tool":
            name = event["name"]
            tool_input = event.get("input", {})
            result = event.get("result", "")
            summary = format_summary(name, tool_input, result)
            render_tool_panel(name, summary)
        elif etype == "error":
            render_error_panel(event["name"], event.get("message", "unknown"))
        elif etype == "response":
            render_response_panel(event["text"])


def main():
    parser = argparse.ArgumentParser(description="AchenCode - AI 编程代理")
    parser.add_argument("--name", default="achen", help="agent 名称")
    parser.add_argument("--system", default=None, help="系统提示词（覆盖默认）")
    parser.add_argument("--provider", default=None, help="LLM 提供商（覆盖 LLM_PROVIDER）")
    parser.add_argument("--model", default=None, help="模型名称（覆盖 LLM_MODEL_ID）")
    parser.add_argument("--api-key", default=None, help="API 密钥（覆盖 LLM_API_KEY）")
    parser.add_argument("--base-url", default=None, help="API 基础 URL（覆盖 LLM_BASE_URL）")
    parser.add_argument("--temperature", type=float, default=None, help="温度参数（覆盖 TEMPERATURE）")

    args = parser.parse_args()

    try:
        # 1. 加载配置
        config = Config.from_env()

        # 2. 初始化 LLM
        try:
            llm = HelloAgentsLLM(
                model=args.model,
                api_key=args.api_key,
                base_url=args.base_url,
                provider=args.provider,
                temperature=args.temperature if args.temperature is not None else config.temperature,
            )
            logger.info(f"LLM 初始化成功: {llm.provider}/{llm.model}")
        except Exception as e:
            logger.error(f"LLM 初始化失败: {e}")
            sys.exit(1)

        # 3. 创建 TranscriptWriter
        sessions_dir = Path(PROJECT_ROOT) / "memory" / "session"
        session_id = generate_session_id()
        transcript_path = sessions_dir / session_id / "messages.jsonl"
        transcript_writer = TranscriptWriter(file_path=transcript_path)
        logger.info(f"Session: {session_id}, transcript: {transcript_path}")

        # 4. 创建 Agent（使用 Rich 子类）
        agent = RichAchenCode(
            name=args.name,
            llm=llm,
            config=config,
            project_root=PROJECT_ROOT,
            system_prompt=args.system,
            on_append=transcript_writer.append,
        )
        logger.info(f"Agent 初始化完成: {agent.name}")

        # 5. PromptSession
        prompt_session = PromptSession(
            history=FileHistory(str(Path(PROJECT_ROOT) / ".chat_history"))
        )

        # 6. Banner
        render_banner(
            model=llm.model,
            provider=llm.provider,
            project="~" + os.path.basename(PROJECT_ROOT),
            session_id=session_id,
        )
        console.print(f"日志: {_log_file}", style="dim")

        # 7. 交互式模式
        while True:
            try:
                user_input = prompt_session.prompt("❯ ").strip()

                if not user_input:
                    continue

                # Slash 命令
                if user_input.startswith("/"):
                    cmd = user_input.strip().lower()
                    cmd_name = cmd.split()[0] if cmd.split() else cmd
                    cmd_args = user_input.strip()[len(cmd_name):].strip() if len(cmd_name) < len(user_input.strip()) else ""

                    if cmd_name in ("/quit", "/q", "/exit"):
                        console.print("\n👋 再见！\n", style="fg")
                        break
                    elif cmd_name == "/help":
                        render_help_table([
                            ("/help", "显示所有可用命令"),
                            ("/status", "显示当前状态"),
                            ("/skills", "列出所有可用技能"),
                            ("/compact", "手动触发上下文压缩"),
                            ("/clear", "清空当前会话"),
                            ("/rollback", "回退到历史消息点"),
                            ("/resume", "恢复到历史 session"),
                            ("/quit, /q", "退出"),
                        ])
                    elif cmd_name == "/status":
                        hm = agent.history_manager
                        render_status_panel(
                            llm_provider=config.llm_provider,
                            llm_model_id=config.llm_model_id,
                            session_id=session_id,
                            message_count=len(hm),
                            token_estimate=hm.estimate_tokens(),
                        )
                    elif cmd_name == "/skills":
                        skills = agent.skill_loader.get_all_skills()
                        render_skills_table(skills)
                    elif cmd_name == "/compact":
                        hm = agent.history_manager
                        if len(hm) == 0:
                            render_failure("当前没有消息，无需压缩。")
                        else:
                            console.print("正在生成摘要...", style="warning")
                            success = agent.manual_compact()
                            if success:
                                render_success(f"压缩完成。当前消息数: {len(hm)}")
                            else:
                                render_failure("压缩失败（摘要生成超时或出错）")
                    elif cmd_name == "/clear":
                        agent.history_manager.clear()
                        new_id = switch_to_new_session_direct(sessions_dir, session_id, transcript_writer, agent)
                        render_success(f"会话已清空，新 session: {new_id}")
                    elif cmd_name == "/rollback":
                        messages = read_messages(transcript_writer.file_path)
                        if not messages:
                            render_failure("当前 session 没有消息。")
                            continue
                        console.print(f"当前 session: {session_id} ({len(messages)} 条消息)")
                        console.print(format_message_list(messages))
                        try:
                            choice = input("输入行号回退（0 取消）: ").strip()
                        except (EOFError, KeyboardInterrupt):
                            console.print("已取消。")
                            continue
                        try:
                            line_num = int(choice)
                        except ValueError:
                            render_failure("无效输入。")
                            continue
                        if line_num <= 0:
                            console.print("已取消。")
                            continue
                        if line_num > len(messages):
                            render_failure(f"无效行号，最大为 {len(messages)}。")
                            continue
                        agent.history_manager.rebuild(messages[:line_num])
                        new_id = switch_to_new_session_direct(sessions_dir, session_id, transcript_writer, agent)
                        render_success(f"已回退到第 {line_num} 条消息。新 session: {new_id}")
                    elif cmd_name == "/resume":
                        _handle_resume(sessions_dir, session_id, agent, transcript_writer)
                    else:
                        render_failure(f"未知命令: {user_input}")
                    continue

                # 执行 Agent 任务
                logger.info(f"用户输入: {user_input[:60]}...")
                result = agent.run(user_input)

            except KeyboardInterrupt:
                console.print("\n👋 再见！\n", style="fg")
                break
            except HelloAgentsException as e:
                render_failure(str(e))
            except Exception as e:
                logger.exception("未预期的错误")
                render_failure(f"未预期的错误: {e}")

    except HelloAgentsException as e:
        render_failure(str(e))
        sys.exit(1)


def switch_to_new_session_direct(sessions_dir: Path, current_session_id: str,
                                   transcript_writer, agent) -> str:
    """创建新 session 并切换（不依赖 SlashContext）"""
    from cli.session_utils import generate_session_id, switch_session
    new_id = generate_session_id()
    transcript_path = sessions_dir / new_id / "messages.jsonl"
    switch_session(
        type("Ctx", (), {"agent": agent, "transcript_writer": transcript_writer, "session_id": current_session_id}),
        new_id,
        transcript_path,
    )
    return new_id


def _handle_resume(sessions_dir: Path, current_session_id: str, agent, transcript_writer) -> None:
    """处理 /resume 命令"""
    if not sessions_dir.exists():
        render_failure("没有历史 session。")
        return

    session_dirs = sorted(
        [d for d in sessions_dir.iterdir() if d.is_dir()],
        key=lambda d: d.name,
        reverse=True,
    )
    session_dirs = [d for d in session_dirs if d.name != current_session_id]
    if not session_dirs:
        render_failure("没有其他历史 session。")
        return

    choices = []
    for session_dir in session_dirs:
        jsonl_path = session_dir / "messages.jsonl"
        messages = read_messages(jsonl_path)
        last_msg = ""
        if messages:
            last_msg = messages[-1].content[:40].replace("\n", " ")
            if len(messages[-1].content) > 40:
                last_msg += "..."
        choices.append((session_dir.name, len(messages), last_msg, jsonl_path))

    console.print("选择要恢复的 session（最新在前）：")
    for i, (sid, count, last, _) in enumerate(choices):
        console.print(f"  {i + 1}. {sid}  ({count}条)  最后: {last}")
    try:
        choice = input("输入序号恢复（0 取消）: ").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("已取消。")
        return

    try:
        idx = int(choice) - 1
    except ValueError:
        render_failure("无效输入。")
        return
    if idx < 0:
        console.print("已取消。")
        return
    if idx >= len(choices):
        render_failure(f"无效序号，最大为 {len(choices)}。")
        return

    sid, _, _, jsonl_path = choices[idx]
    messages = read_messages(jsonl_path)
    if not messages:
        render_failure(f"Session {sid} 没有消息。")
        return

    agent.history_manager.rebuild(messages)
    switch_session(
        type("Ctx", (), {"agent": agent, "transcript_writer": transcript_writer, "session_id": current_session_id}),
        sid,
        jsonl_path,
    )
    render_success(f"已恢复到 session: {sid}（{len(messages)} 条消息）")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Run all tests**

```bash
pytest tests/ -v
```

- [ ] **Step 4: Commit**

```bash
git add main.py
git rm -r cli/slash_commands.py cli/commands/ 2>/dev/null; git add cli/
git commit -m "feat: RichAchenCode subclass + slash commands in main.py"
```

---

### Task 7: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Update CLAUDE.md**

In the Architecture section, update the "ReAct Loop" and module tree to reflect the new _console() pattern. Add note about RichAchenCode subclass. Remove references to cli/ slash command registry.

- [ ] **Step 2: Run tests**

```bash
pytest tests/ -v
```

- [ ] **Step 3: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md for subclass-override UI architecture"
```

---

### Task 8: Final Verification

- [ ] **Step 1: Run full test suite**

```bash
pytest tests/ -v
```

- [ ] **Step 2: Verify imports**

```bash
python -c "
from ui.console import get_console
from ui.theme import GRUVBOX_DARK
from ui.formatter import format_summary
from ui.components import render_banner, render_step_line, render_tool_panel, render_response_panel
from agents.achen_code import AchenCode
print('All imports OK')
"
```

- [ ] **Step 3: Verify cli/ cleanup**

```bash
ls cli/commands/ 2>&1  # should fail: No such file or directory
ls cli/slash_commands.py 2>&1  # should fail: No such file or directory
ls cli/session_utils.py 2>&1  # should succeed
```

- [ ] **Step 4: Final commit**

```bash
git add -A
git commit -m "refactor: complete terminal UI v3 implementation"
```
