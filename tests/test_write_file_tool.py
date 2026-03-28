"""WriteFileTool 测试"""

import pytest
from pathlib import Path
from tools.builtin.write_file import WriteFileTool
from tools.base import ToolResult


@pytest.fixture
def write_file_tool(temp_project):
    """WriteFileTool fixture"""
    return WriteFileTool(project_root=temp_project.root)


def test_write_file_tool_init(temp_project):
    """测试 WriteFileTool 初始化"""
    tool = WriteFileTool(project_root=temp_project.root)
    assert tool.name == "write_file"
    assert tool._project_root.samefile(temp_project.root)


def test_write_file_tool_get_parameters():
    """测试获取工具参数"""
    tool = WriteFileTool(project_root=Path.cwd())
    params = tool.get_parameters()

    assert len(params) == 2
    assert params[0].name == "path"
    assert params[1].name == "content"
    assert all(p.required for p in params)


def test_write_new_file(write_file_tool, temp_project):
    """测试写入新文件"""
    result = write_file_tool.run({
        "path": "test_read_existing_file.txt",
        "content": "Hello World"
    })

    assert isinstance(result, ToolResult)
    assert result.status == "success"
    assert "test_read_existing_file.txt" in result.text

    # 验证文件已创建
    file_path = temp_project.root / "test_read_existing_file.txt"
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "Hello World"


def test_write_file_with_absolute_path(write_file_tool, temp_project):
    """测试使用绝对路径写入文件"""
    file_path = temp_project.root / "test_write_absolute.txt"
    result = write_file_tool.run({
        "path": str(file_path),
        "content": "Absolute Path Test"
    })

    assert result.status == "success"
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "Absolute Path Test"


def test_write_file_with_relative_path(write_file_tool, temp_project):
    """测试使用相对路径写入文件"""
    result = write_file_tool.run({
        "path": "subdir/nested.txt",
        "content": "Nested File"
    })

    assert result.status == "success"

    file_path = temp_project.root / "subdir" / "nested.txt"
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "Nested File"


def test_overwrite_existing_file(write_file_tool, temp_project):
    """测试覆盖已存在的文件"""
    # 创建文件
    temp_project.create_file("test_read_existing_file.txt", "Old Content")

    # 覆盖文件
    result = write_file_tool.run({
        "path": "test_read_existing_file.txt",
        "content": "New Content"
    })

    assert result.status == "success"

    # 验证内容已更新
    file_path = temp_project.root / "test_read_existing_file.txt"
    assert file_path.read_text(encoding="utf-8") == "New Content"


def test_write_empty_file(write_file_tool, temp_project):
    """测试写入空文件"""
    result = write_file_tool.run({
        "path": "test_write_empty.txt",
        "content": ""
    })

    assert result.status == "success"

    file_path = temp_project.root / "test_write_empty.txt"
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == ""


def test_write_multiline_content(write_file_tool, temp_project):
    """测试写入多行内容"""
    content = "Line 1\nLine 2\nLine 3"
    result = write_file_tool.run({
        "path": "test_write_multiline.txt",
        "content": content
    })

    assert result.status == "success"

    file_path = temp_project.root / "test_write_multiline.txt"
    assert file_path.read_text(encoding="utf-8") == content


def test_write_unicode_content(write_file_tool, temp_project):
    """测试写入 Unicode 内容"""
    content = "你好世界\nHello 世界 🌍"
    result = write_file_tool.run({
        "path": "test_write_unicode.txt",
        "content": content
    })

    assert result.status == "success"

    file_path = temp_project.root / "test_write_unicode.txt"
    assert file_path.read_text(encoding="utf-8") == content


def test_write_file_missing_path(write_file_tool):
    """测试缺少路径参数"""
    result = write_file_tool.run({
        "content": "Test"
    })

    assert result.status == "error"
    assert "路径" in result.error or "不能为空" in result.error


def test_write_file_missing_content(write_file_tool, temp_project):
    """测试缺少内容参数（使用默认空字符串）"""
    result = write_file_tool.run({
        "path": "test_missing_content.txt"
    })

    # 内容参数有默认值，应该成功
    assert result.status == "success"


def test_create_nested_directories(write_file_tool, temp_project):
    """测试自动创建嵌套目录"""
    result = write_file_tool.run({
        "path": "a/b/c/d/file.txt",
        "content": "Deep File"
    })

    assert result.status == "success"

    file_path = temp_project.root / "a" / "b" / "c" / "d" / "file.txt"
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "Deep File"


def test_write_file_with_special_characters(write_file_tool, temp_project):
    """测试写入包含特殊字符的内容"""
    content = "Hello\n\tWorld\t\n\"Quotes\"\n'Single'"
    result = write_file_tool.run({
        "path": "test_write_special.txt",
        "content": content
    })

    assert result.status == "success"

    file_path = temp_project.root / "test_write_special.txt"
    assert file_path.read_text(encoding="utf-8") == content


def test_write_large_content(write_file_tool, temp_project):
    """测试写入大文件"""
    content = "x" * 10000  # 10KB
    result = write_file_tool.run({
        "path": "test_write_large.txt",
        "content": content
    })

    assert result.status == "success"

    file_path = temp_project.root / "test_write_large.txt"
    assert file_path.read_text(encoding="utf-8") == content
    assert len(file_path.read_text(encoding="utf-8")) == 10000
