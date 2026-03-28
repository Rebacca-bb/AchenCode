"""ReadFileTool 测试"""

import pytest
from pathlib import Path
from tools.builtin.read_file import ReadFileTool
from tools.base import ToolResult


@pytest.fixture
def read_file_tool(temp_project):
    """ReadFileTool fixture"""
    return ReadFileTool(project_root=temp_project.root)


def test_read_file_tool_init(temp_project):
    """测试 ReadFileTool 初始化"""
    tool = ReadFileTool(project_root=temp_project.root)
    assert tool.name == "read_file"
    assert tool._project_root.samefile(temp_project.root)


def test_read_file_tool_get_parameters():
    """测试获取工具参数"""
    tool = ReadFileTool(project_root=Path.cwd())
    params = tool.get_parameters()

    assert len(params) == 1
    assert params[0].name == "path"
    assert params[0].type == "string"
    assert params[0].required is True


def test_read_existing_file(read_file_tool, temp_project):
    """测试读取存在的文件"""
    temp_project.create_file("test_read_existing_file.txt", "Hello World")

    result = read_file_tool.run({"path": "test_read_existing_file.txt"})

    assert isinstance(result, ToolResult)
    assert result.status == "success"
    assert result.text == "Hello World"


def test_read_file_with_absolute_path(read_file_tool, temp_project):
    """测试使用绝对路径读取文件"""
    temp_project.create_file("test_read_existing_file.txt", "Absolute Path Test")

    result = read_file_tool.run({"path": str(temp_project.root / "test_read_existing_file.txt")})

    assert result.status == "success"
    assert "Absolute Path Test" in result.text


def test_read_file_with_relative_path(read_file_tool, temp_project):
    """测试使用相对路径读取文件"""
    temp_project.create_file("subdir/unique_subdir_file.txt", "Relative Path")

    result = read_file_tool.run({"path": "subdir/unique_subdir_file.txt"})

    assert result.status == "success"
    assert "Relative Path" in result.text


def test_read_nonexistent_file(read_file_tool):
    """测试读取不存在的文件"""
    result = read_file_tool.run({"path": "nonexistent.txt"})

    assert result.status == "error"
    assert "读取失败" in result.error or "不存在" in result.error or "No such file" in result.error


def test_read_empty_path(read_file_tool):
    """测试空路径"""
    result = read_file_tool.run({"path": ""})

    assert result.status == "error"


def test_read_directory(read_file_tool, temp_project):
    """测试读取目录"""
    temp_project.create_dir("test_dir")

    result = read_file_tool.run({"path": "test_dir"})

    assert result.status == "error"
    assert "目录" in result.error or "不是文件" in result.error


def test_read_file_with_multiline_content(read_file_tool, temp_project):
    """测试读取多行文件"""
    content = "Line 1\nLine 2\nLine 3"
    temp_project.create_file("test_write_multiline.txt", content)

    result = read_file_tool.run({"path": "test_write_multiline.txt"})

    assert result.status == "success"
    assert result.text == content


def test_read_file_with_special_characters(read_file_tool, temp_project):
    """测试读取包含特殊字符的文件"""
    content = "Hello\n\tWorld\t\nTest"
    temp_project.create_file("test_write_special.txt", content)

    result = read_file_tool.run({"path": "test_write_special.txt"})

    assert result.status == "success"
    assert result.text == content


def test_read_file_unicode_content(read_file_tool, temp_project):
    """测试读取 Unicode 内容"""
    content = "你好世界\nHello 世界 🌍"
    temp_project.create_file("test_write_unicode.txt", content)

    result = read_file_tool.run({"path": "test_write_unicode.txt"})

    assert result.status == "success"
    assert result.text == content
