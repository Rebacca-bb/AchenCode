"""ToolRegistry 测试"""

import pytest
from pathlib import Path
from tools.registry import ToolRegistry
from tools.builtin.bash import BashTool
from tools.builtin.read_file import ReadFileTool
from tools.builtin.write_file import WriteFileTool

CWD = Path.cwd()


def test_tool_registry_init():
    """测试工具注册表初始化"""
    registry = ToolRegistry()
    assert len(registry._tools) == 0


def test_register_tool():
    """测试注册工具"""
    registry = ToolRegistry()
    tool = BashTool(project_root=CWD)

    registry.register_tool(tool)

    assert len(registry._tools) == 1
    assert "bash" in registry._tools
    assert registry._tools["bash"] == tool


def test_register_multiple_tools():
    """测试注册多个工具"""
    registry = ToolRegistry()

    bash = BashTool(project_root=CWD)
    read = ReadFileTool(project_root=CWD)
    write = WriteFileTool(project_root=CWD)

    registry.register_tool(bash)
    registry.register_tool(read)
    registry.register_tool(write)

    assert len(registry._tools) == 3
    assert "bash" in registry._tools
    assert "read_file" in registry._tools
    assert "write_file" in registry._tools


def test_get_tool():
    """测试获取工具"""
    registry = ToolRegistry()
    tool = BashTool(project_root=CWD)
    registry.register_tool(tool)

    retrieved = registry.get_tool("bash")

    assert retrieved is not None
    assert retrieved == tool


def test_get_nonexistent_tool():
    """测试获取不存在的工具"""
    registry = ToolRegistry()

    retrieved = registry.get_tool("nonexistent")

    assert retrieved is None


def test_get_openai_tools():
    """测试获取 OpenAI 格式工具列表"""
    registry = ToolRegistry()
    registry.register_tool(BashTool(project_root=CWD))
    registry.register_tool(ReadFileTool(project_root=CWD))

    openai_tools = registry.get_openai_tools()

    assert len(openai_tools) == 2
    assert all("type" in tool for tool in openai_tools)
    assert all("function" in tool for tool in openai_tools)


def test_openai_tool_format():
    """测试 OpenAI 工具格式"""
    registry = ToolRegistry()
    registry.register_tool(BashTool(project_root=CWD))

    openai_tools = registry.get_openai_tools()
    bash_tool = openai_tools[0]

    assert bash_tool["type"] == "function"
    assert "name" in bash_tool["function"]
    assert "description" in bash_tool["function"]
    assert "parameters" in bash_tool["function"]
    assert bash_tool["function"]["name"] == "bash"


def test_execute_tool_success(temp_project):
    """测试执行工具成功"""
    registry = ToolRegistry()
    tool = BashTool(project_root=temp_project.root)
    registry.register_tool(tool)

    result = registry.get_tool("bash").run({"command": "echo test"})

    # 注意：当前 ToolRegistry 的 execute_tool 已被删除
    # 所以这里测试的是直接获取工具后执行
    assert result.status == "success"


def test_register_duplicate_tool():
    """测试注册重复工具（覆盖）"""
    registry = ToolRegistry()

    tool1 = BashTool(project_root=CWD)
    tool2 = BashTool(project_root=CWD)

    registry.register_tool(tool1)
    registry.register_tool(tool2)

    assert len(registry._tools) == 1
    assert registry._tools["bash"] == tool2  # 应该被覆盖


def test_get_openai_tools_empty():
    """测试空注册表的 OpenAI 工具列表"""
    registry = ToolRegistry()

    openai_tools = registry.get_openai_tools()

    assert len(openai_tools) == 0
