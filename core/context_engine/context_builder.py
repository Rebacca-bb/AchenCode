"""上下文构建器 - 简化版

负责构建 LLM 的 messages 列表，包括：
- L1: 系统提示词 + 工具描述
- L2: 项目规则（CODE_LAW.md）
- L3: 对话历史
- L4: 当前用户输入
"""

from pathlib import Path
from typing import List, Dict, Any, Optional
import logging
import runpy

logger = logging.getLogger(__name__)


class ContextBuilder:
    """
    上下文构建器（简化版）

    职责：
    1. 加载系统提示词
    2. 构建工具描述
    3. 组装完整的 messages 列表
    """

    def __init__(
        self,
        tool_registry,
        project_root: str,
        system_prompt_override: Optional[str] = None,
        skills_prompt: str = "",
    ):
        """
        初始化上下文构建器

        Args:
            tool_registry: 工具注册表实例
            project_root: 项目根目录
            system_prompt_override: 可选的系统提示词覆盖（如果为None，从默认路径加载）
            skills_prompt: 技能列表文本（用于替换 skill_prompt 中的占位符）
        """
        self.tool_registry = tool_registry
        self.project_root = Path(project_root)
        self.system_prompt_override = system_prompt_override
        self.skills_prompt = skills_prompt
        self._cached_code_law: str = ""
        self._cached_code_law_mtime: float = 0.0

    def build_messages(self, history_messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        构建完整的 messages 列表

        Args:
            history_messages: 历史消息列表（来自 HistoryManager）

        Returns:
            完整的 messages 列表，可直接传给 LLM
        """
        messages: List[Dict[str, Any]] = []

        # L1: 系统提示词 + 工具描述
        system_message = self._build_system_message()
        if system_message:
            messages.append(system_message)

        # L2: 项目规则 (CODE_LAW.md)
        code_law = self._load_code_law()
        if code_law:
            messages.append({
                "role": "system",
                "content": f"# 项目规则 (CODE_LAW)\n{code_law}",
            })

        # L3/L4: 历史消息（包含对话历史和当前用户输入）
        messages.extend(history_messages)

        return messages

    def _build_system_message(self) -> Optional[Dict[str, Any]]:
        """构建系统消息（L1层）"""
        # 加载系统提示词
        system_prompt = self._load_system_prompt()

        if not system_prompt or not system_prompt.strip():
            return None

        # 构建工具描述
        tools_description = self._build_tools_description()

        # 替换模板中的 {tools} 占位符
        system_prompt = system_prompt.replace("{tools}", tools_description)

        return {
            "role": "system",
            "content": system_prompt.strip(),
        }

    def _build_tools_description(self) -> str:
        """构建工具描述（简单列表 + 详细 prompts）"""
        parts = []

        # 1. 简单工具列表（快速参考）
        tools = self.tool_registry.get_openai_tools()
        if tools:
            descriptions = []
            for tool in tools:
                function = tool.get("function", {})
                name = function.get("name", "unknown")
                desc = function.get("description", "无描述")
                descriptions.append(f"- **{name}**: {desc}")
            parts.append("**可用工具**：\n\n" + "\n".join(descriptions))

        # 2. 详细工具 prompts（从文件加载）
        tool_prompts = self._load_tool_prompts()
        if tool_prompts:
            parts.append("\n\n---\n\n**工具详细说明**：\n\n" + tool_prompts)

        return "\n\n".join(parts) if parts else "**可用工具**：暂无工具"

    def _load_tool_prompts(self) -> str:
        """加载所有工具的 prompt（从 prompts/tools_prompts/）"""
        prompts_dir = self.project_root / "prompts" / "tools_prompts"
        if not prompts_dir.exists():
            return ""

        prompts = []
        for path in sorted(prompts_dir.glob("*.py")):
            if path.name.startswith("__"):
                continue

            try:
                data = runpy.run_path(str(path))
                for name, value in data.items():
                    if name.endswith("_prompt") and isinstance(value, str):
                        prompt_value = value.strip()
                        # 替换技能列表占位符
                        if "{{available_skills}}" in prompt_value:
                            prompt_value = prompt_value.replace("{{available_skills}}", self.skills_prompt)
                        prompts.append(prompt_value)
            except (ImportError, SyntaxError) as e:
                logger.warning(f"加载工具 prompt 失败: {path} - {e}")
                continue

        return "\n\n".join(prompts)

    def _load_system_prompt(self) -> str:
        """加载 系统prompt"""
        if self.system_prompt_override:
            return self.system_prompt_override

        prompt_path = self.project_root / "prompts" / "agents_prompts" / "achencode_system_prompt.py"
        if not prompt_path.exists():
            return ""

        data = runpy.run_path(str(prompt_path))
        prompt = data.get("system_prompt", "")
        return prompt if isinstance(prompt, str) else ""

    def _load_code_law(self) -> str:
        """加载 CODE_LAW.md（带 mtime 缓存）"""
        code_law_path = self.project_root / "CODE_LAW.md"
        if not code_law_path.exists():
            return ""
        try:
            mtime = code_law_path.stat().st_mtime
        except OSError:
            return ""
        if self._cached_code_law_mtime == mtime and self._cached_code_law:
            return self._cached_code_law
        try:
            self._cached_code_law = code_law_path.read_text(encoding="utf-8")
        except OSError:
            self._cached_code_law = ""
        self._cached_code_law_mtime = mtime
        return self._cached_code_law
