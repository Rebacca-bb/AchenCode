"""TodoWriteTool 测试"""

import pytest
from tools.builtin.todo_manager import TodoManager
from tools.builtin.todo_write import TodoWriteTool
from tools.base import ToolResult


@pytest.fixture
def todo_manager():
    return TodoManager()


@pytest.fixture
def todo_tool(todo_manager):
    return TodoWriteTool(todo_manager=todo_manager)


class TestTodoWriteToolInit:

    def test_name(self, todo_tool):
        assert todo_tool.name == "todo_write"

    def test_description(self, todo_tool):
        assert "待办" in todo_tool.description

    def test_parameters(self, todo_tool):
        params = todo_tool.get_parameters()
        assert len(params) == 1
        assert params[0].name == "todos"
        assert params[0].type == "array"
        assert params[0].required is True

    def test_openai_format_includes_items_schema(self, todo_tool):
        schema = todo_tool.to_openai_format()
        props = schema["function"]["parameters"]["properties"]
        assert "todos" in props
        assert props["todos"]["type"] == "array"
        assert "items" in props["todos"]
        item_props = props["todos"]["items"]["properties"]
        assert "content" in item_props
        assert "status" in item_props
        assert "activeForm" in item_props
        assert set(props["todos"]["items"]["properties"]["status"]["enum"]) == {"pending", "in_progress", "completed"}


class TestTodoWriteToolRun:

    def test_run_success(self, todo_tool, todo_manager):
        result = todo_tool.run({
            "todos": [
                {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            ]
        })
        assert isinstance(result, ToolResult)
        assert result.status == "success"
        assert "任务A" in result.text
        assert len(todo_manager.items) == 1

    def test_run_validation_error(self, todo_tool):
        result = todo_tool.run({"todos": [{"status": "pending"}]})
        assert result.status == "error"

    def test_run_empty_todos(self, todo_tool):
        result = todo_tool.run({"todos": []})
        assert result.status == "success"

    def test_run_missing_todos(self, todo_tool):
        result = todo_tool.run({})
        assert result.status == "error"
