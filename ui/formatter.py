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


def _inner_text(data: dict) -> str:
    """从 _execute_tool 返回的外层 dict 提取 ToolResult.text"""
    inner = data.get("data", {})
    if isinstance(inner, dict):
        return inner.get("text", "")
    return str(inner) if inner else ""


def format_summary(tool_name: str, tool_input: dict, result: str) -> str:
    try:
        data = json.loads(result) if isinstance(result, str) else result
    except (json.JSONDecodeError, TypeError):
        return _truncate(str(result))

    handler = _FORMATTERS.get(tool_name)
    if handler:
        return handler(tool_input, data)

    text = _inner_text(data)
    return _truncate(text) if text else _truncate(str(data))


def _format_read_file(tool_input: dict, data: dict) -> str:
    path = tool_input.get("path", "?")
    text = _inner_text(data)
    lines = text.count("\n") + 1 if text else 0
    size = len(text.encode("utf-8"))
    return f"{path} → {lines} lines, {_format_bytes(size)}"


def _format_write_file(tool_input: dict, data: dict) -> str:
    path = tool_input.get("path", "?")
    text = _inner_text(data)
    lines = text.count("\n") + 1 if text else 0
    return f"{path} → {lines} lines written"


def _format_edit_file(tool_input: dict, data: dict) -> str:
    path = tool_input.get("path", "?")
    return f"{path} → edited"


def _format_bash(tool_input: dict, data: dict) -> str:
    command = tool_input.get("command", "?")
    status = data.get("status", "")
    if status == "error":
        err = data.get("error", {})
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
        return f"{command} → error: {_truncate(msg, 50)}"

    text = _inner_text(data)
    if text.strip():
        last_lines = text.strip().split("\n")[-3:]
        return f"{command} → {'; '.join(last_lines)}"
    return f"{command} → (empty)"


def _format_list_files(tool_input: dict, data: dict) -> str:
    dir_path = tool_input.get("path", ".")
    text = _inner_text(data)
    # 统计非空行数（排除表头行）
    lines = [l for l in text.split("\n") if l.strip()]
    return f"{dir_path} → {len(lines)} entries"


def _format_glob(tool_input: dict, data: dict) -> str:
    pattern = tool_input.get("pattern", "?")
    text = _inner_text(data)
    matches = [l for l in text.split("\n") if l.strip()]
    return f'"{pattern}" → {len(matches)} matches'


def _format_grep(tool_input: dict, data: dict) -> str:
    pattern = tool_input.get("pattern", "?")
    text = _inner_text(data)
    matches = [l for l in text.split("\n") if l.strip()]
    return f'"{pattern}" → {len(matches)} matches'


def _format_task(tool_input: dict, data: dict) -> str:
    task_type = tool_input.get("subagent_type", "general")
    text = _inner_text(data)
    lines = text.count("\n") + 1 if text else 0
    return f"{task_type} subagent → {lines} lines"


def _format_todo_write(tool_input: dict, data: dict) -> str:
    text = _inner_text(data)
    return _truncate(text) if text else "todo updated"


def _format_skill(tool_input: dict, data: dict) -> str:
    skill_name = tool_input.get("name", "?")
    text = _inner_text(data)
    size = len(text.encode("utf-8")) if text else 0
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
