"""TaskTool 测试"""

import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageToolCall, Function
from tools.builtin.task import (
    TaskTool, SubagentRunner,
    SUBAGENT_TOOLS, VALID_SUBAGENT_TYPES, MAX_SUBAGENT_STEPS,
)
from tools.base import ToolResult
from tools.registry import ToolRegistry
from tools.builtin.bash import BashTool
from tools.builtin.read_file import ReadFileTool
from tools.builtin.write_file import WriteFileTool
from tools.builtin.edit_file import EditFileTool
from tools.builtin.list_files import ListFilesTool
from tools.builtin.glob import GlobTool
from tools.builtin.grep import GrepTool
from tools.builtin.todo_write import TodoWriteTool


@pytest.fixture
def parent_registry(temp_project):
    registry = ToolRegistry()
    registry.register_tool(BashTool(project_root=temp_project.root))
    registry.register_tool(ReadFileTool(project_root=temp_project.root))
    registry.register_tool(WriteFileTool(project_root=temp_project.root))
    registry.register_tool(EditFileTool(project_root=temp_project.root))
    registry.register_tool(ListFilesTool(project_root=temp_project.root))
    registry.register_tool(GlobTool(project_root=temp_project.root))
    registry.register_tool(GrepTool(project_root=temp_project.root))
    registry.register_tool(TodoWriteTool(project_root=temp_project.root))
    return registry


@pytest.fixture
def mock_llm():
    return MagicMock()


@pytest.fixture
def task_tool(temp_project, parent_registry, mock_llm):
    return TaskTool(
        project_root=temp_project.root,
        llm=mock_llm,
        parent_registry=parent_registry,
    )


# ── 常量测试 ──

class TestConstants:
    def test_valid_subagent_types(self):
        assert VALID_SUBAGENT_TYPES == {"general", "explore", "summary", "plan"}

    def test_max_steps(self):
        assert MAX_SUBAGENT_STEPS == 30

    def test_subagent_tools_includes_new_tools(self):
        assert "list_files" in SUBAGENT_TOOLS
        assert "glob" in SUBAGENT_TOOLS
        assert "grep" in SUBAGENT_TOOLS

    def test_subagent_tools_excludes_write_edit(self):
        assert "write_file" not in SUBAGENT_TOOLS
        assert "edit_file" not in SUBAGENT_TOOLS
        assert "task" not in SUBAGENT_TOOLS
        assert "bash" not in SUBAGENT_TOOLS
        assert "load_skill" not in SUBAGENT_TOOLS

    def test_subagent_tools_includes_todo_write(self):
        assert "todo_write" in SUBAGENT_TOOLS


# ── TaskTool 初始化测试 ──

class TestTaskToolInit:
    def test_name(self, task_tool):
        assert task_tool.name == "task"

    def test_description(self, task_tool):
        assert "task" in task_tool.description.lower() or "subagent" in task_tool.description.lower()

    def test_parameters(self, task_tool):
        params = task_tool.get_parameters()
        assert len(params) == 3
        names = {p.name for p in params}
        assert names == {"description", "prompt", "subagent_type"}
        for p in params:
            assert p.required is True

    def test_filtered_registry_has_no_task_tool(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("task") is None

    def test_filtered_registry_has_todo_write(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("todo_write") is not None

    def test_filtered_registry_has_no_skill(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("load_skill") is None

    def test_filtered_registry_has_no_bash(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("bash") is None


# ── TaskTool 参数验证测试 ──

class TestTaskToolValidation:
    def test_run_missing_all_params(self, task_tool):
        result = task_tool.run({})
        assert result.status == "error"
        assert "description" in result.error

    def test_run_missing_prompt(self, task_tool):
        result = task_tool.run({"description": "test", "subagent_type": "general"})
        assert result.status == "error"
        assert "prompt" in result.error

    def test_run_missing_subagent_type(self, task_tool):
        result = task_tool.run({"description": "test", "prompt": "do something"})
        assert result.status == "error"
        assert "subagent_type" in result.error

    def test_run_invalid_subagent_type(self, task_tool):
        result = task_tool.run({
            "description": "test",
            "prompt": "do something",
            "subagent_type": "invalid_type",
        })
        assert result.status == "error"
        assert "invalid_type" in result.error

    def test_run_empty_description(self, task_tool):
        result = task_tool.run({
            "description": "",
            "prompt": "do something",
            "subagent_type": "general",
        })
        assert result.status == "error"

    def test_run_empty_prompt(self, task_tool):
        result = task_tool.run({
            "description": "test",
            "prompt": "",
            "subagent_type": "general",
        })
        assert result.status == "error"


# ── TaskTool 运行测试 ──

class TestTaskToolRun:
    def _mock_llm_response(self, mock_llm, text="任务完成摘要"):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = text
        mock_response.choices[0].message.tool_calls = None
        mock_llm.invoke_raw.return_value = mock_response

    def test_run_returns_final_text(self, task_tool, mock_llm):
        self._mock_llm_response(mock_llm, "任务完成摘要")
        result = task_tool.run({
            "description": "测试任务",
            "prompt": "读取 test.txt",
            "subagent_type": "general",
        })
        assert result.status == "success"
        assert "任务完成摘要" in result.text

    def test_run_system_prompt_contains_type_prompt(self, task_tool, mock_llm):
        self._mock_llm_response(mock_llm, "done")
        task_tool.run({
            "description": "测试",
            "prompt": "探索代码",
            "subagent_type": "explore",
        })
        call_args = mock_llm.invoke_raw.call_args
        messages = call_args[0][0]
        system_msgs = [m for m in messages if m["role"] == "system"]
        assert len(system_msgs) == 1
        assert "探索" in system_msgs[0]["content"]

    def test_run_system_prompt_contains_description(self, task_tool, mock_llm):
        self._mock_llm_response(mock_llm, "done")
        task_tool.run({
            "description": "分析认证流程",
            "prompt": "查找认证相关文件",
            "subagent_type": "explore",
        })
        call_args = mock_llm.invoke_raw.call_args
        messages = call_args[0][0]
        system_msgs = [m for m in messages if m["role"] == "system"]
        assert "分析认证流程" in system_msgs[0]["content"]

    def test_run_uses_fresh_history(self, task_tool, mock_llm):
        self._mock_llm_response(mock_llm, "result")
        task_tool.run({"description": "t1", "prompt": "task1", "subagent_type": "general"})
        call_count_1 = mock_llm.invoke_raw.call_count
        task_tool.run({"description": "t2", "prompt": "task2", "subagent_type": "general"})
        assert mock_llm.invoke_raw.call_count == call_count_1 + 1

    def test_run_max_steps(self, task_tool, mock_llm):
        """subagent 达到最大步数时返回提示"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = ""
        # 使用真实 pydantic model 模拟 tool_calls
        mock_response.choices[0].message.tool_calls = [
            ChatCompletionMessageToolCall(
                id="call_1", type="function",
                function=Function(name="bash", arguments="{}"),
            )
        ]
        mock_llm.invoke_raw.return_value = mock_response
        result = task_tool.run({
            "description": "测试",
            "prompt": "执行任务",
            "subagent_type": "general",
        })
        assert result.status == "success"
        assert "最大步数" in result.text


# ── SubagentRunner 测试 ──

class TestSubagentRunner:
    def test_init(self):
        runner = SubagentRunner(
            llm=MagicMock(),
            tool_registry=ToolRegistry(),
            system_prompt="test prompt",
            project_root=Path("/tmp"),
        )
        assert runner.system_prompt == "test prompt"
        assert runner.messages == []

    def test_run_creates_messages(self):
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "final answer"
        mock_response.choices[0].message.tool_calls = None
        mock_llm.invoke_raw.return_value = mock_response

        runner = SubagentRunner(
            llm=mock_llm,
            tool_registry=ToolRegistry(),
            system_prompt="system",
            project_root=Path("/tmp"),
        )
        result = runner.run("do task")

        assert result == "final answer"
        assert len(runner.messages) >= 2
        assert runner.messages[0] == {"role": "system", "content": "system"}
        assert runner.messages[1] == {"role": "user", "content": "do task"}


# ── 工具过滤测试 ──

class TestToolFiltering:
    def test_all_types_get_same_tools(self, task_tool):
        """所有 subagent 类型使用相同的工具集"""
        # _create_filtered_registry 不接受类型参数，统一白名单
        registry = task_tool._create_filtered_registry()
        tool_names = frozenset(name for name, _ in registry._tools.items())
        assert tool_names == SUBAGENT_TOOLS

    def test_subagent_has_read_and_todo_write(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("read_file") is not None
        assert registry.get_tool("todo_write") is not None

    def test_subagent_has_list_files_glob_grep(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("list_files") is not None
        assert registry.get_tool("glob") is not None
        assert registry.get_tool("grep") is not None

    def test_subagent_no_write_edit(self, task_tool):
        registry = task_tool._create_filtered_registry()
        assert registry.get_tool("write_file") is None
        assert registry.get_tool("edit_file") is None
        assert registry.get_tool("load_skill") is None
