"""TodoWriteTool 测试"""

import pytest
from pathlib import Path
from tools.builtin.todo_write import TodoWriteTool, MAX_TODO_COUNT, MAX_CONTENT_LENGTH
from tools.base import ToolResult


@pytest.fixture
def todo_tool(temp_project):
    return TodoWriteTool(project_root=temp_project.root)


class TestTodoWriteToolInit:

    def test_name(self, todo_tool):
        assert todo_tool.name == "todo_write"

    def test_description(self, todo_tool):
        assert "任务" in todo_tool.description or "todo" in todo_tool.description.lower()

    def test_initial_state(self, todo_tool):
        assert todo_tool._todos == []
        assert todo_tool.has_pending() is False

    def test_parameters(self, todo_tool):
        params = todo_tool.get_parameters()
        assert len(params) == 2
        names = {p.name for p in params}
        assert names == {"summary", "todos"}
        assert all(p.required for p in params)

    def test_openai_format_includes_items_schema(self, todo_tool):
        schema = todo_tool.to_openai_format()
        props = schema["function"]["parameters"]["properties"]
        assert "summary" in props
        assert "todos" in props
        assert props["todos"]["type"] == "array"
        assert "items" in props["todos"]
        item_props = props["todos"]["items"]["properties"]
        assert "content" in item_props
        assert "status" in item_props
        assert set(item_props["status"]["enum"]) == {"cancelled", "completed", "in_progress", "pending"}


class TestTodoWriteToolValidation:

    def test_missing_summary(self, todo_tool):
        result = todo_tool.run({"todos": [{"content": "任务", "status": "pending"}]})
        assert result.status == "error"
        assert "summary" in result.error

    def test_empty_summary(self, todo_tool):
        result = todo_tool.run({"summary": "  ", "todos": [{"content": "任务", "status": "pending"}]})
        assert result.status == "error"

    def test_missing_todos(self, todo_tool):
        result = todo_tool.run({"summary": "测试"})
        assert result.status == "error"
        assert "todos" in result.error

    def test_todos_not_array(self, todo_tool):
        result = todo_tool.run({"summary": "测试", "todos": "not array"})
        assert result.status == "error"

    def test_too_many_todos(self, todo_tool):
        items = [{"content": f"任务{i}", "status": "pending"} for i in range(MAX_TODO_COUNT + 1)]
        result = todo_tool.run({"summary": "测试", "todos": items})
        assert result.status == "error"
        assert str(MAX_TODO_COUNT) in result.error

    def test_item_not_object(self, todo_tool):
        result = todo_tool.run({"summary": "测试", "todos": ["not object"]})
        assert result.status == "error"

    def test_item_missing_content(self, todo_tool):
        result = todo_tool.run({"summary": "测试", "todos": [{"status": "pending"}]})
        assert result.status == "error"
        assert "content" in result.error

    def test_item_empty_content(self, todo_tool):
        result = todo_tool.run({"summary": "测试", "todos": [{"content": "  ", "status": "pending"}]})
        assert result.status == "error"

    def test_item_invalid_status(self, todo_tool):
        result = todo_tool.run({"summary": "测试", "todos": [{"content": "任务", "status": "invalid"}]})
        assert result.status == "error"
        assert "status" in result.error

    def test_content_too_long(self, todo_tool):
        long_content = "a" * (MAX_CONTENT_LENGTH + 1)
        result = todo_tool.run({"summary": "测试", "todos": [{"content": long_content, "status": "pending"}]})
        assert result.status == "error"
        assert str(MAX_CONTENT_LENGTH) in result.error

    def test_multiple_in_progress(self, todo_tool):
        result = todo_tool.run({
            "summary": "测试",
            "todos": [
                {"content": "任务A", "status": "in_progress"},
                {"content": "任务B", "status": "in_progress"},
            ],
        })
        assert result.status == "error"
        assert "in_progress" in result.error


class TestTodoWriteToolRun:

    def test_success(self, todo_tool):
        result = todo_tool.run({
            "summary": "测试任务",
            "todos": [{"content": "任务A", "status": "pending"}],
        })
        assert result.status == "success"
        assert "任务A" in result.text
        assert len(todo_tool._todos) == 1

    def test_overwrite(self, todo_tool):
        todo_tool.run({
            "summary": "第一次",
            "todos": [{"content": "任务A", "status": "pending"}, {"content": "任务B", "status": "pending"}],
        })
        assert len(todo_tool._todos) == 2

        todo_tool.run({
            "summary": "覆盖",
            "todos": [{"content": "任务C", "status": "in_progress"}],
        })
        assert len(todo_tool._todos) == 1
        assert todo_tool._todos[0]["content"] == "任务C"

    def test_empty_list(self, todo_tool):
        result = todo_tool.run({"summary": "清空", "todos": []})
        assert result.status == "success"
        assert todo_tool._todos == []

    def test_all_statuses(self, todo_tool):
        result = todo_tool.run({
            "summary": "测试",
            "todos": [
                {"content": "待办", "status": "pending"},
                {"content": "进行中", "status": "in_progress"},
                {"content": "已完成", "status": "completed"},
                {"content": "已取消", "status": "cancelled"},
            ],
        })
        assert result.status == "success"
        assert "[ ]" in result.text
        assert "[>]" in result.text
        assert "[x]" in result.text
        assert "[~]" in result.text

    def test_recap_in_response(self, todo_tool):
        result = todo_tool.run({
            "summary": "测试",
            "todos": [
                {"content": "任务A", "status": "completed"},
                {"content": "任务B", "status": "in_progress"},
                {"content": "任务C", "status": "pending"},
            ],
        })
        assert result.status == "success"
        assert "[1/3]" in result.text
        assert "In progress: 任务B" in result.text
        assert "Pending: 任务C" in result.text

    def test_persistence_on_all_done(self, todo_tool, temp_project):
        result = todo_tool.run({
            "summary": "全部完成",
            "todos": [
                {"content": "任务A", "status": "completed"},
                {"content": "任务B", "status": "cancelled"},
            ],
        })
        assert result.status == "success"
        assert "已保存" in result.text
        # 验证文件创建
        todos_dir = temp_project.root / "memory" / "todos"
        assert todos_dir.exists()
        md_files = list(todos_dir.glob("*.md"))
        assert len(md_files) == 1
        content = md_files[0].read_text(encoding="utf-8")
        assert "全部完成" in content
        assert "任务A" in content


class TestHasPending:

    def test_has_pending_true(self, todo_tool):
        todo_tool.run({
            "summary": "测试",
            "todos": [{"content": "任务", "status": "pending"}],
        })
        assert todo_tool.has_pending() is True

    def test_has_pending_in_progress(self, todo_tool):
        todo_tool.run({
            "summary": "测试",
            "todos": [{"content": "任务", "status": "in_progress"}],
        })
        assert todo_tool.has_pending() is True

    def test_has_pending_false_all_completed(self, todo_tool):
        todo_tool.run({
            "summary": "测试",
            "todos": [{"content": "任务", "status": "completed"}],
        })
        assert todo_tool.has_pending() is False

    def test_has_pending_false_all_cancelled(self, todo_tool):
        todo_tool.run({
            "summary": "测试",
            "todos": [{"content": "任务", "status": "cancelled"}],
        })
        assert todo_tool.has_pending() is False

    def test_has_pending_false_empty(self, todo_tool):
        assert todo_tool.has_pending() is False
