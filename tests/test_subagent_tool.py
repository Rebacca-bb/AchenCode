"""SubagentTool 测试"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from tools.builtin.subagent import SubagentTool, SUBAGENT_SYSTEM_PROMPT, EXCLUDED_TOOLS, MAX_SUBAGENT_STEPS
from tools.base import ToolResult
from tools.registry import ToolRegistry
from tools.builtin.bash import BashTool
from tools.builtin.read_file import ReadFileTool


@pytest.fixture
def parent_registry(temp_project):
    registry = ToolRegistry()
    registry.register_tool(BashTool(project_root=temp_project.root))
    registry.register_tool(ReadFileTool(project_root=temp_project.root))
    registry.register_tool(MagicMock(name="todo_write", description="todo"))
    registry.register_tool(MagicMock(name="subagent", description="subagent"))
    return registry


@pytest.fixture
def mock_llm():
    return MagicMock()


@pytest.fixture
def subagent_tool(temp_project, parent_registry, mock_llm):
    return SubagentTool(
        project_root=temp_project.root,
        llm=mock_llm,
        parent_registry=parent_registry,
    )


class TestSubagentToolInit:

    def test_name(self, subagent_tool):
        assert subagent_tool.name == "subagent"

    def test_description(self, subagent_tool):
        assert "subagent" in subagent_tool.description.lower() or "子任务" in subagent_tool.description

    def test_parameters(self, subagent_tool):
        params = subagent_tool.get_parameters()
        assert len(params) == 1
        assert params[0].name == "task"
        assert params[0].type == "string"
        assert params[0].required is True

    def test_child_registry_excludes_todo_write_and_subagent(self, subagent_tool):
        assert subagent_tool._child_registry.get_tool("todo_write") is None
        assert subagent_tool._child_registry.get_tool("subagent") is None

    def test_child_registry_includes_bash_and_read(self, subagent_tool):
        assert subagent_tool._child_registry.get_tool("bash") is not None
        assert subagent_tool._child_registry.get_tool("read_file") is not None


class TestSubagentToolRun:

    def test_run_missing_task(self, subagent_tool):
        result = subagent_tool.run({})
        assert result.status == "error"
        assert "task" in result.error

    def test_run_empty_task(self, subagent_tool):
        result = subagent_tool.run({"task": ""})
        assert result.status == "error"

    def test_run_returns_final_text(self, subagent_tool, mock_llm):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "任务完成摘要"
        mock_response.choices[0].message.tool_calls = None
        mock_llm.invoke_raw.return_value = mock_response

        result = subagent_tool.run({"task": "读取 test.txt 文件"})
        assert result.status == "success"
        assert "任务完成摘要" in result.text

    def test_run_calls_llm_with_system_prompt(self, subagent_tool, mock_llm):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "done"
        mock_response.choices[0].message.tool_calls = None
        mock_llm.invoke_raw.return_value = mock_response

        subagent_tool.run({"task": "test task"})

        call_args = mock_llm.invoke_raw.call_args
        messages = call_args[0][0]
        system_msgs = [m for m in messages if m["role"] == "system"]
        assert len(system_msgs) == 1
        assert "subagent" in system_msgs[0]["content"].lower()

    def test_run_uses_fresh_history(self, subagent_tool, mock_llm):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "result"
        mock_response.choices[0].message.tool_calls = None
        mock_llm.invoke_raw.return_value = mock_response

        subagent_tool.run({"task": "task1"})
        call_count_1 = mock_llm.invoke_raw.call_count

        subagent_tool.run({"task": "task2"})
        assert mock_llm.invoke_raw.call_count == call_count_1 + 1


class TestConstants:

    def test_excluded_tools(self):
        assert "todo_write" in EXCLUDED_TOOLS
        assert "subagent" in EXCLUDED_TOOLS

    def test_max_steps(self):
        assert MAX_SUBAGENT_STEPS == 30

    def test_system_prompt_exists(self):
        assert SUBAGENT_SYSTEM_PROMPT is not None
        assert len(SUBAGENT_SYSTEM_PROMPT) > 0
