"""Skill 工具 - 两层技能加载

Layer 1（系统提示词）：技能元数据已注入系统提示词，LLM 看到有哪些技能可用。
Layer 2（按需加载）：调用此工具时返回完整技能内容。
"""

import logging
from pathlib import Path
from typing import Any, Dict, List

from tools.base import Tool, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class SkillTool(Tool):
    """加载指定技能的完整内容"""

    name = "load_skill"
    description = "加载指定技能的完整说明文档。先查看系统提示词中的可用技能列表，再调用此工具获取详情。"

    def __init__(self, project_root: Path, skill_loader):
        super().__init__(
            name=self.name,
            description=self.description,
            project_root=project_root,
        )
        self._skill_loader = skill_loader

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="name",
                type="string",
                description="技能名称（从可用技能列表中选择）",
                required=True,
            ),
            ToolParameter(
                name="arguments",
                type="string",
                description="传递给技能的参数（替换技能体中的 $ARGUMENTS 占位符）",
                required=False,
                default="",
            ),
        ]

    def run(self, params: Dict[str, Any]) -> ToolResult:
        name = params.get("name", "")
        arguments = params.get("arguments", "")

        if not name:
            return ToolResult(status="error", error="name 参数不能为空")

        body = self._skill_loader.load_skill_body(name, arguments)
        if body is None:
            available = ", ".join(self._skill_loader.get_all_skills().keys())
            return ToolResult(
                status="error",
                error=f"技能 '{name}' 不存在。可用技能: {available or '无'}",
            )

        logger.info(f"加载 Skill: {name}")
        return ToolResult(status="success", text=body)
