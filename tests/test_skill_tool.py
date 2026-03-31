"""SkillTool 测试"""

import pytest
from tools.builtin.skill import SkillTool
from core.skills.skill_loader import SkillLoader


class TestSkillTool:

    def _make_loader(self, temp_project):
        temp_project.create_dir("skills/commit")
        temp_project.create_file("skills/commit/SKILL.md",
            "---\nname: commit\ndescription: 创建提交\n---\n\n# Commit\n\n提交代码。"
        )
        return SkillLoader(skills_dir=temp_project.root / "skills")

    def test_load_skill_success(self, temp_project):
        """测试成功加载技能"""
        loader = self._make_loader(temp_project)
        tool = SkillTool(project_root=temp_project.root, skill_loader=loader)

        result = tool.run({"name": "commit"})
        assert result.status == "success"
        assert "# Commit" in result.text
        assert '<skill name="commit">' in result.text

    def test_load_skill_not_found(self, temp_project):
        """测试加载不存在的技能"""
        loader = self._make_loader(temp_project)
        tool = SkillTool(project_root=temp_project.root, skill_loader=loader)

        result = tool.run({"name": "nonexistent"})
        assert result.status == "error"
        assert "不存在" in result.error

    def test_load_skill_empty_name(self, temp_project):
        """测试空名称"""
        loader = self._make_loader(temp_project)
        tool = SkillTool(project_root=temp_project.root, skill_loader=loader)

        result = tool.run({"name": ""})
        assert result.status == "error"

    def test_load_skill_with_arguments(self, temp_project):
        """测试带参数加载（arguments 追加到 body 末尾）"""
        temp_project.create_dir("skills/review")
        temp_project.create_file("skills/review/SKILL.md",
            "---\nname: review\ndescription: 代码审查\n---\n\n# Review\n\n按规范审查代码。"
        )
        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        tool = SkillTool(project_root=temp_project.root, skill_loader=loader)

        result = tool.run({"name": "review", "arguments": "PR #123"})
        assert result.status == "success"
        assert "# Review" in result.text
        assert "ARGUMENTS: PR #123" in result.text

    def test_tool_openai_format(self, temp_project):
        """测试 to_openai_format 包含正确 schema"""
        loader = self._make_loader(temp_project)
        tool = SkillTool(project_root=temp_project.root, skill_loader=loader)

        schema = tool.to_openai_format()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "load_skill"
        props = schema["function"]["parameters"]["properties"]
        assert "name" in props
        assert "arguments" in props
        # name required, arguments optional
        assert "name" in schema["function"]["parameters"]["required"]
        assert "arguments" not in schema["function"]["parameters"]["required"]

    def test_load_real_skills_from_project(self):
        """测试加载项目实际的 skills 目录"""
        from pathlib import Path
        project_root = Path(__file__).parent.parent
        loader = SkillLoader(skills_dir=project_root / "skills")

        skills = loader.get_all_skills()
        assert len(skills) >= 3
        assert "pdf" in skills
        assert "code-review" in skills
        assert "agent-builder" in skills

        # 测试 Layer 1 文本
        text = loader.get_skill_list_text()
        assert "**可用技能**：" in text
        assert "pdf" in text

        # 测试 Layer 2 加载
        body = loader.load_skill_body("pdf")
        assert body is not None
        assert '<skill name="pdf">' in body
