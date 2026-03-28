"""EditFileTool 测试"""
import pytest
from pathlib import Path
from tools.builtin.edit_file import EditFileTool


@pytest.fixture
def edit_tool(temp_project):
    return EditFileTool(project_root=temp_project.root)


class TestEditFileToolInit:
    """初始化测试"""

    def test_edit_tool_name(self, edit_tool):
        assert edit_tool.name == "edit_file"

    def test_edit_tool_description(self, edit_tool):
        assert edit_tool.description == "精确替换文件中的文本（仅替换第一次匹配）"

    def test_edit_tool_parameters(self, edit_tool):
        params = edit_tool.get_parameters()
        names = [p.name for p in params]
        assert "path" in names
        assert "old_text" in names
        assert "new_text" in names


class TestEditFileToolParams:
    """参数校验测试"""

    def test_missing_path(self, edit_tool):
        result = edit_tool.run({"old_text": "a", "new_text": "b"})
        assert result.status == "error"
        assert "路径" in result.error

    def test_missing_old_text(self, edit_tool):
        result = edit_tool.run({"path": "f.txt", "new_text": "b"})
        assert result.status == "error"
        assert "old_text" in result.error

    def test_missing_new_text(self, edit_tool):
        result = edit_tool.run({"path": "f.txt", "old_text": "a"})
        assert result.status == "error"
        assert "new_text" in result.error

    def test_file_not_found(self, edit_tool):
        result = edit_tool.run({
            "path": "nonexistent.txt",
            "old_text": "a",
            "new_text": "b",
        })
        assert result.status == "error"
        assert "不存在" in result.error

    def test_path_is_directory(self, temp_project):
        temp_project.create_dir("mydir")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "mydir",
            "old_text": "a",
            "new_text": "b",
        })
        assert result.status == "error"
        assert "目录" in result.error

    def test_text_not_found(self, temp_project):
        temp_project.create_file("edit_src.txt", "hello world")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_src.txt",
            "old_text": "foo",
            "new_text": "bar",
        })
        assert result.status == "error"
        assert "未在文件中找到" in result.error


class TestEditFileToolReplace:
    """替换功能测试"""

    def test_replace_single_occurrence(self, temp_project):
        temp_project.create_file("edit_single.txt", "hello world")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_single.txt",
            "old_text": "hello",
            "new_text": "hi",
        })
        assert result.status == "success"
        assert "第 1/1" in result.text
        content = (temp_project.root / "edit_single.txt").read_text()
        assert content == "hi world"

    def test_replace_first_occurrence_only(self, temp_project):
        temp_project.create_file("edit_multi.txt", "aaa bbb aaa")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_multi.txt",
            "old_text": "aaa",
            "new_text": "ccc",
        })
        assert result.status == "success"
        assert "第 1/2" in result.text
        content = (temp_project.root / "edit_multi.txt").read_text()
        assert content == "ccc bbb aaa"

    def test_replace_multiline(self, temp_project):
        temp_project.create_file("edit_ml.txt", "line1\nline2\nline3")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_ml.txt",
            "old_text": "line2\n",
            "new_text": "LINE2\nLINE2.5\n",
        })
        assert result.status == "success"
        assert "+1 行" in result.text
        content = (temp_project.root / "edit_ml.txt").read_text()
        assert content == "line1\nLINE2\nLINE2.5\nline3"

    def test_delete_text(self, temp_project):
        temp_project.create_file("edit_del.txt", "keep this\nremove this\nkeep this too")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_del.txt",
            "old_text": "remove this\n",
            "new_text": "",
        })
        assert result.status == "success"
        assert "-1 行" in result.text
        content = (temp_project.root / "edit_del.txt").read_text()
        assert "remove" not in content
        assert content == "keep this\nkeep this too"

    def test_replace_preserves_indentation(self, temp_project):
        temp_project.create_file("edit_indent.txt", "    def foo():\n        pass")
        tool = EditFileTool(project_root=temp_project.root)
        tool.run({
            "path": "edit_indent.txt",
            "old_text": "        pass",
            "new_text": "        return True",
        })
        content = (temp_project.root / "edit_indent.txt").read_text()
        assert content == "    def foo():\n        return True"

    def test_replace_with_unicode(self, temp_project):
        temp_project.create_file("edit_unicode.txt", "你好世界")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_unicode.txt",
            "old_text": "世界",
            "new_text": "Python",
        })
        assert result.status == "success"
        content = (temp_project.root / "edit_unicode.txt").read_text()
        assert content == "你好Python"

    def test_replace_with_empty_new_text(self, temp_project):
        temp_project.create_file("edit_empty.txt", "beforeAFTERafter")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_empty.txt",
            "old_text": "AFTER",
            "new_text": "",
        })
        assert result.status == "success"
        content = (temp_project.root / "edit_empty.txt").read_text()
        assert content == "beforeafter"

    def test_no_line_change(self, temp_project):
        temp_project.create_file("edit_nochg.txt", "abc")
        tool = EditFileTool(project_root=temp_project.root)
        result = tool.run({
            "path": "edit_nochg.txt",
            "old_text": "abc",
            "new_text": "def",
        })
        assert result.status == "success"
        assert "行数不变" in result.text
