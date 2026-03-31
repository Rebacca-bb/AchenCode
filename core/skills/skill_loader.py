"""Skill 加载器 - 发现和加载 skills/ 目录下的技能文件

两层加载机制：
- Layer 1（系统提示词）：技能元数据列表（name + description），让 LLM 知道有哪些技能可用
- Layer 2（按需加载）：调用 load_skill 时返回完整技能 body，替换 $ARGUMENTS
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Skill:
    """单个 Skill 的数据"""
    name: str
    description: str
    body: str


class SkillLoader:
    """扫描 skills/ 目录，加载所有 SKILL.md"""

    def __init__(self, skills_dir: Path):
        self._skills_dir = skills_dir
        self._skills: Dict[str, Skill] = {}
        self._load_all()

    def _load_all(self):
        """扫描 skills/*/**/SKILL.md"""
        if not self._skills_dir.exists():
            logger.info(f"skills 目录不存在: {self._skills_dir}")
            return

        for sub_dir in sorted(self._skills_dir.iterdir()):
            if not sub_dir.is_dir():
                continue
            skill_file = sub_dir / "SKILL.md"
            if not skill_file.exists():
                continue
            skill = self._parse_skill_file(skill_file)
            if skill:
                self._skills[skill.name] = skill
                logger.info(f"加载 Skill: {skill.name}")

    def _parse_skill_file(self, path: Path) -> Optional[Skill]:
        """解析 SKILL.md（YAML frontmatter + markdown body）"""
        content = path.read_text(encoding="utf-8")
        if content.startswith("\ufeff"):
            content = content[1:]

        if not content.startswith("---"):
            logger.warning(f"SKILL.md 缺少 YAML frontmatter: {path}")
            return None

        end = content.find("---", 3)
        if end == -1:
            return None

        frontmatter_text = content[3:end].strip()
        body = content[end + 3:].strip()

        # 简单解析 frontmatter（只有 name 和 description 两个字段）
        name = ""
        description = ""
        for line in frontmatter_text.split("\n"):
            if ":" in line:
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key == "name":
                    name = value
                elif key == "description":
                    description = value

        if not name:
            logger.warning(f"SKILL.md 缺少 name: {path}")
            return None

        return Skill(name=name, description=description, body=body)

    def get_skill(self, name: str) -> Optional[Skill]:
        """按名称获取技能"""
        return self._skills.get(name)

    def get_all_skills(self) -> Dict[str, Skill]:
        """获取所有已加载的技能"""
        return self._skills

    def get_skill_list_text(self) -> str:
        """生成 Layer 1 文本（注入系统提示词用）"""
        if not self._skills:
            return ""
        lines = ["**可用技能**："]
        for skill in self._skills.values():
            lines.append(f"- **{skill.name}**: {skill.description}")
        return "\n".join(lines)

    def load_skill_body(self, name: str, arguments: str = "") -> Optional[str]:
        """Layer 2：返回技能完整 body（XML 标签包裹），arguments 追加到末尾"""
        skill = self._skills.get(name)
        if skill is None:
            return None

        body = skill.body
        if arguments:
            body = body + "\n\nARGUMENTS: " + arguments

        return f'<skill name="{name}">\n{body}\n</skill>'
