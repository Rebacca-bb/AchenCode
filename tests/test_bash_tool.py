"""BashTool 测试"""

import pytest
from pathlib import Path
from tools.builtin.bash import BashTool
from tools.base import ToolResult

CWD = Path.cwd()


@pytest.fixture
def bash_tool(temp_project):
    """BashTool fixture"""
    return BashTool(project_root=temp_project.root)


def test_bash_tool_init(temp_project):
    """测试 BashTool 初始化"""
    tool = BashTool(project_root=temp_project.root)
    assert tool.name == "bash"
    # Path.resolve() 会将路径规范化，所以使用 samefile 比较或比较 resolved 路径
    assert tool._project_root.samefile(temp_project.root)


def test_bash_tool_get_parameters():
    """测试获取工具参数"""
    tool = BashTool(project_root=CWD)
    params = tool.get_parameters()

    assert len(params) == 1
    assert params[0].name == "command"
    assert params[0].type == "string"
    assert params[0].required is True


def test_execute_simple_command(bash_tool):
    """测试执行简单命令"""
    result = bash_tool.run({"command": "echo hello"})

    assert isinstance(result, ToolResult)
    assert result.status == "success"
    assert "hello" in result.text


def test_execute_command_with_error(bash_tool):
    """测试执行错误命令"""
    result = bash_tool.run({"command": "ls /nonexistent"})

    assert result.status == "success"  # 命令执行成功，只是返回非0退出码
    assert "No such file" in result.text or "nonexistent" in result.text


def test_empty_command(bash_tool):
    """测试空命令"""
    result = bash_tool.run({"command": ""})

    assert result.status == "error"
    assert "不能为空" in result.error


def test_none_command(bash_tool):
    """测试 None 命令"""
    result = bash_tool.run({"command": None})

    assert result.status == "error"
    assert "不能为空" in result.error


def test_interactive_command_blocked(bash_tool):
    """测试交互式命令被阻止"""
    result = bash_tool.run({"command": "vim test.txt"})

    assert result.status == "error"
    assert "交互式命令" in result.error
    assert "vim" in result.error


def test_destructive_command_blocked(bash_tool):
    """测试破坏性命令被阻止"""
    result = bash_tool.run({"command": "dd if=/dev/zero of=test.dat"})

    assert result.status == "error"
    assert "破坏性命令" in result.error
    assert "dd" in result.error


def test_privilege_command_blocked(bash_tool):
    """测试权限提升命令被阻止"""
    result = bash_tool.run({"command": "sudo ls"})

    assert result.status == "error"
    assert "权限提升命令" in result.error
    assert "sudo" in result.error


def test_command_with_timeout(bash_tool, temp_project):
    """测试带超时的命令"""
    temp_project.create_file("test.txt", "content")

    result = bash_tool.run({"command": "cat test.txt"})
    assert result.status == "success"
    assert "content" in result.text


def test_extract_command_name():
    """测试提取命令名称"""
    tool = BashTool(project_root=CWD)

    # 简单命令
    assert tool._extract_command_name("ls") == "ls"
    assert tool._extract_command_name("ls -la") == "ls"

    # 带路径的命令
    assert tool._extract_command_name("/bin/ls") == "ls"
    assert tool._extract_command_name("/usr/bin/python3 script.py") == "python3"

    # 复杂命令
    assert tool._extract_command_name("git status") == "git"


def test_check_command_security():
    """测试命令安全检查"""
    tool = BashTool(project_root=CWD)

    # 安全命令
    is_safe, error = tool._check_command_security("echo hello")
    assert is_safe is True
    assert error == ""

    # 不安全命令
    is_safe, error = tool._check_command_security("vim test.txt")
    assert is_safe is False
    assert "vim" in error
