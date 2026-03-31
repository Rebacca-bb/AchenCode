"""ui/formatter.py 测试"""

import json
from ui.formatter import format_summary, _truncate, _format_bytes


def _result(text: str) -> str:
    return json.dumps({"status": "success", "data": {"status": "success", "text": text, "error": None}}, ensure_ascii=False)


def _error_result(msg: str) -> str:
    return json.dumps({"status": "error", "error": {"code": "EXECUTION_ERROR", "message": msg}, "data": {}}, ensure_ascii=False)


def test_format_read_file():
    text = "line1\nline2\nline3"
    summary = format_summary("read_file", {"path": "tools/base.py"}, _result(text))
    assert "tools/base.py" in summary
    assert "3 lines" in summary


def test_format_write_file():
    summary = format_summary("write_file", {"path": "new.py"}, _result("a\nb\nc\nd\ne"))
    assert "new.py" in summary
    assert "5 lines written" in summary


def test_format_edit_file():
    summary = format_summary("edit_file", {"path": "x.py"}, _result("ok"))
    assert "x.py" in summary
    assert "edited" in summary


def test_format_bash_success():
    summary = format_summary("bash", {"command": "pytest"}, _result("line1\npassed 3 tests"))
    assert "pytest" in summary
    assert "passed 3 tests" in summary


def test_format_bash_error():
    summary = format_summary("bash", {"command": "ls /x"}, _error_result("file not found"))
    assert "error" in summary
    assert "file not found" in summary


def test_format_list_files():
    text = "drwxr-xr-x  dir\nfile1.py\nfile2.py"
    summary = format_summary("list_files", {"path": "tools/"}, _result(text))
    assert "tools/" in summary
    assert "3 entries" in summary


def test_format_glob():
    text = "a.py\nb.py\nc.py"
    summary = format_summary("glob", {"pattern": "*.py"}, _result(text))
    assert "3 matches" in summary


def test_format_grep():
    text = "file1.py:3:match1\nfile2.py:7:match2\nfile3.py:1:match3\nfile4.py:2:match4\nfile5.py:5:match5"
    summary = format_summary("grep", {"pattern": "X"}, _result(text))
    assert "5 matches" in summary


def test_format_task():
    summary = format_summary("task", {"subagent_type": "explore"}, _result("result line1\nresult line2"))
    assert "explore" in summary
    assert "2 lines" in summary


def test_format_todo_write():
    summary = format_summary("todo_write", {"action": "add"}, _result("added 3 tasks"))
    assert "added 3 tasks" in summary


def test_format_skill():
    content = "x" * 2048
    summary = format_summary("skill", {"name": "code-review"}, _result(content))
    assert "code-review" in summary
    assert "KB" in summary


def test_format_unknown_tool():
    summary = format_summary("unknown", {}, _result("result data here"))
    assert len(summary) <= 83


def test_format_invalid_json():
    summary = format_summary("read", {}, "not json")
    assert "not json" in summary


def test_truncate():
    assert _truncate("short", 80) == "short"
    assert len(_truncate("a" * 100, 80)) == 80
    assert _truncate("a" * 100, 80).endswith("...")


def test_format_bytes():
    assert _format_bytes(500) == "500B"
    assert _format_bytes(1500) == "1.5KB"
