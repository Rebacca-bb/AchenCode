"""SkillLoader 测试"""

import pytest
from core.skills.skill_loader import SkillLoader, Skill


class TestSkillLoader:
    """SkillLoader 单元测试"""

    def test_load_skills_from_directory(self, temp_project):
        """测试从 skills/ 目录加载技能"""
        temp_project.create_dir("skills/commit")
        temp_project.create_file("skills/commit/SKILL.md",
            "---\nname: commit\ndescription: 创建 Git 提交\n---\n\n# Commit\n\n提交代码。"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        assert "commit" in loader.get_all_skills()

    def test_skill_metadata(self, temp_project):
        """测试技能元数据解析"""
        temp_project.create_dir("skills/pdf")
        temp_project.create_file("skills/pdf/SKILL.md",
            "---\nname: pdf\ndescription: 处理 PDF 文件\n---\n\n# PDF\n\n处理文件。"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        skill = loader.get_skill("pdf")
        assert skill.name == "pdf"
        assert skill.description == "处理 PDF 文件"
        assert "# PDF" in skill.body

    def test_nonexistent_skills_dir(self, temp_project):
        """skills/ 目录不存在时正常返回"""
        loader = SkillLoader(skills_dir=temp_project.root / "nonexistent")
        assert loader.get_all_skills() == {}

    def test_missing_frontmatter(self, temp_project):
        """缺少 frontmatter 的 SKILL.md 被跳过"""
        temp_project.create_dir("skills/bad")
        temp_project.create_file("skills/bad/SKILL.md", "# No frontmatter")

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        assert "bad" not in loader.get_all_skills()

    def test_load_skill_body(self, temp_project):
        """测试加载技能完整内容（XML 包裹）"""
        temp_project.create_dir("skills/greet")
        temp_project.create_file("skills/greet/SKILL.md",
            "---\nname: greet\ndescription: 打招呼\n---\n\n# 打招呼\n\n向用户问好。"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        body = loader.load_skill_body("greet")
        assert "向用户问好" in body
        assert '<skill name="greet">' in body

    def test_arguments_appended_to_body(self, temp_project):
        """arguments 追加到 body 末尾"""
        temp_project.create_dir("skills/echo")
        temp_project.create_file("skills/echo/SKILL.md",
            "---\nname: echo\ndescription: 回声\n---\n\n# Echo\n\n处理任务。"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        body = loader.load_skill_body("echo", "检查错误处理")
        assert "# Echo" in body
        assert "ARGUMENTS: 检查错误处理" in body

    def test_arguments_appended_when_no_placeholder(self, temp_project):
        """body 中没有 $ARGUMENTS 时，arguments 追加到末尾"""
        temp_project.create_dir("skills/review")
        temp_project.create_file("skills/review/SKILL.md",
            "---\nname: review\ndescription: 代码审查\n---\n\n# 代码审查\n\n按规范审查代码。"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        body = loader.load_skill_body("review", "审查 src/main.py")
        assert "ARGUMENTS: 审查 src/main.py" in body
        assert "# 代码审查" in body

    def test_no_arguments(self, temp_project):
        """不传 arguments 时，body 原样返回"""
        temp_project.create_dir("skills/simple")
        temp_project.create_file("skills/simple/SKILL.md",
            "---\nname: simple\ndescription: 简单技能\n---\n\n# Simple\n\nJust do it."
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        body = loader.load_skill_body("simple")
        assert "Just do it." in body
        assert "ARGUMENTS" not in body

    def test_get_skill_list_text(self, temp_project):
        """测试 Layer 1 文本生成"""
        temp_project.create_dir("skills/a")
        temp_project.create_file("skills/a/SKILL.md",
            "---\nname: a\ndescription: 技能A\n---\n\nBody A"
        )
        temp_project.create_dir("skills/b")
        temp_project.create_file("skills/b/SKILL.md",
            "---\nname: b\ndescription: 技能B\n---\n\nBody B"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        text = loader.get_skill_list_text()
        assert "**可用技能**：" in text
        assert "技能A" in text
        assert "技能B" in text

    def test_get_skill_list_text_empty(self, temp_project):
        """无技能时返回空字符串"""
        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        assert loader.get_skill_list_text() == ""

    def test_skill_is_frozen(self, temp_project):
        """Skill dataclass 是不可变的"""
        temp_project.create_dir("skills/test")
        temp_project.create_file("skills/test/SKILL.md",
            "---\nname: test\ndescription: 测试\n---\n\nBody"
        )

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        skill = loader.get_skill("test")
        import dataclasses
        assert dataclasses.is_dataclass(skill)
        # frozen=True 不允许修改属性
        try:
            skill.name = "changed"
            assert False, "Should not allow mutation"
        except dataclasses.FrozenInstanceError:
            pass

    def test_skips_non_skill_files(self, temp_project):
        """只加载 SKILL.md，忽略其他文件"""
        temp_project.create_dir("skills/good")
        temp_project.create_file("skills/good/SKILL.md",
            "---\nname: good\ndescription: 好\n---\n\nGood body"
        )
        temp_project.create_dir("skills/readme")
        temp_project.create_file("skills/readme/README.md", "Not a skill")

        loader = SkillLoader(skills_dir=temp_project.root / "skills")
        assert "good" in loader.get_all_skills()
        assert "readme" not in loader.get_all_skills()
