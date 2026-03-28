"""Task 工具 - 将子任务委派给独立的 subagent

核心设计：
- 上下文隔离：subagent 有全新 messages[]，不继承父 agent 对话历史
- 四种 agent 类型：general/explore/summary/plan
- 工具过滤：allow list，每种类型只能访问允许的工具
- 直接构建 messages[]，不使用 ContextBuilder
- 禁止递归：subagent 工具集不包含 task
- 摘要返回：只返回最终文本
"""
import json
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path

from tools.base import Tool, ToolResult, ToolParameter
from tools.registry import ToolRegistry

from prompts.tools_prompts.task_prompt import task_prompt
from prompts.agents_prompts.subagent_general_prompt import SUBAGENT_GENERAL_PROMPT
from prompts.agents_prompts.subagent_explore_prompt import SUBAGENT_EXPLORE_PROMPT
from prompts.agents_prompts.subagent_summary_prompt import SUBAGENT_SUMMARY_PROMPT
from prompts.agents_prompts.subagent_plan_prompt import SUBAGENT_PLAN_PROMPT

logger = logging.getLogger(__name__)

# ── 常量 ──

TOOL_ACCESS = {
    "general": {"bash", "read_file", "write_file", "edit_file"},
    "explore": {"bash", "read_file"},
    "summary": {"bash", "read_file"},
    "plan":    {"bash", "read_file"},
}

VALID_SUBAGENT_TYPES = {"general", "explore", "summary", "plan"}

MAX_SUBAGENT_STEPS = 30

_PROMPT_MAP = {
    "general": SUBAGENT_GENERAL_PROMPT,
    "explore": SUBAGENT_EXPLORE_PROMPT,
    "summary": SUBAGENT_SUMMARY_PROMPT,
    "plan":    SUBAGENT_PLAN_PROMPT,
}


def _get_subagent_prompt(subagent_type: str) -> str:
    return _PROMPT_MAP.get(subagent_type, SUBAGENT_GENERAL_PROMPT)


# ── SubagentRunner ──

class SubagentRunner:
    """运行 subagent 的 ReAct 循环，直接构建 messages[]，不依赖 ContextBuilder。"""

    def __init__(
        self,
        llm,
        tool_registry: ToolRegistry,
        system_prompt: str,
        project_root: Path,
        max_steps: int = MAX_SUBAGENT_STEPS,
    ):
        self.llm = llm
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.project_root = project_root
        self.max_steps = max_steps
        self.messages: List[Dict[str, str]] = []

    def run(self, task_prompt_text: str) -> str:
        self.messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task_prompt_text},
        ]
        tools_schema = self.tool_registry.get_openai_tools()

        for _ in range(self.max_steps):
            raw_response = self.llm.invoke_raw(
                self.messages, tools=tools_schema, tool_choice="auto"
            )
            response_text = self._extract_content(raw_response) or ""
            tool_calls = self._extract_tool_calls(raw_response)

            if tool_calls:
                self.messages.append({
                    "role": "assistant",
                    "content": str(response_text),
                    "tool_calls": tool_calls,
                })
                for call in tool_calls:
                    tool_name = call["name"]
                    tool_call_id = call["id"]
                    tool_input, parse_err = self._ensure_json_input(call.get("arguments"))

                    if parse_err:
                        observation = json.dumps({
                            "status": "error",
                            "error": {"code": "INVALID_PARAM", "message": f"参数解析错误: {parse_err}"},
                            "data": {},
                        }, ensure_ascii=False)
                    else:
                        observation = self._execute_tool(tool_name, tool_input)

                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": observation,
                    })
            else:
                self.messages.append({
                    "role": "assistant",
                    "content": response_text,
                })
                return response_text

        return "subagent 达到最大步数"

    @staticmethod
    def _extract_content(raw_response) -> Optional[str]:
        if hasattr(raw_response, "choices"):
            content = raw_response.choices[0].message.content
        elif isinstance(raw_response, dict) and raw_response.get("choices"):
            content = raw_response["choices"][0]["message"].get("content")
        else:
            return None
        if isinstance(content, list):
            return "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return content

    @staticmethod
    def _extract_tool_calls(raw_response) -> list:
        def _get_attr(obj, key):
            if obj is None:
                return None
            if isinstance(obj, dict):
                return obj.get(key)
            return getattr(obj, key, None)

        choices = _get_attr(raw_response, "choices")
        if not choices:
            return []
        message = _get_attr(choices[0], "message")
        if not message:
            return []
        tool_calls = _get_attr(message, "tool_calls") or []
        calls = []
        for call in tool_calls:
            fn = _get_attr(call, "function") or {}
            name = _get_attr(fn, "name") or _get_attr(call, "name")
            arguments = _get_attr(fn, "arguments") or _get_attr(call, "arguments") or {}
            call_id = _get_attr(call, "id")
            calls.append({"id": call_id, "name": name, "arguments": arguments})
        return calls

    @staticmethod
    def _ensure_json_input(raw) -> tuple:
        if raw is None:
            return {}, None
        if isinstance(raw, (dict, list)):
            return raw, None
        s = str(raw).strip()
        if not s:
            return {}, None
        try:
            return json.loads(s), None
        except Exception as exc:
            return None, str(exc)

    def _execute_tool(self, tool_name: str, tool_input: dict) -> str:
        tool = self.tool_registry.get_tool(tool_name)
        if tool is None:
            return json.dumps({
                "status": "error",
                "error": {"code": "TOOL_NOT_FOUND", "message": f"Tool '{tool_name}' not found."},
                "data": {},
            }, ensure_ascii=False)
        try:
            result = tool.run(tool_input)
            return json.dumps({
                "status": "success",
                "data": result.__dict__ if hasattr(result, "__dict__") else result,
            }, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({
                "status": "error",
                "error": {"code": "EXECUTION_ERROR", "message": str(exc)},
                "data": {},
            }, ensure_ascii=False)


# ── TaskTool ──

class TaskTool(Tool):
    """将子任务委派给独立 subagent 的工具。

    根据 subagent_type 选择工具集和系统提示词，
    通过 SubagentRunner 在隔离上下文中执行。
    """

    name = "task"

    def __init__(self, project_root: Path, llm, parent_registry: ToolRegistry):
        super().__init__(
            name=self.name,
            description=task_prompt,
            project_root=project_root,
        )
        self._llm = llm
        self._parent_registry = parent_registry

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="description", type="string",
                          description="任务简短摘要", required=True),
            ToolParameter(name="prompt", type="string",
                          description="完整任务指令", required=True),
            ToolParameter(name="subagent_type", type="string",
                          description="general | explore | summary | plan", required=True),
        ]

    def run(self, params: Dict[str, Any]) -> ToolResult:
        description = params.get("description")
        prompt = params.get("prompt")
        subagent_type = params.get("subagent_type", "")

        # 验证 description
        if not description or not str(description).strip():
            return ToolResult(status="error", error="description 参数不能为空")

        # 验证 prompt
        if not prompt or not str(prompt).strip():
            return ToolResult(status="error", error="prompt 参数不能为空")

        # 验证 subagent_type
        if subagent_type not in VALID_SUBAGENT_TYPES:
            return ToolResult(
                status="error",
                error=f"无效的 subagent_type '{subagent_type}'，可选: {', '.join(sorted(VALID_SUBAGENT_TYPES))}",
            )

        description = str(description).strip()
        prompt = str(prompt).strip()

        logger.info(f"Task subagent 启动: [{subagent_type}] {description[:80]}...")

        try:
            result = self._run_subagent(description, prompt, subagent_type)
            logger.info(f"Task subagent 完成: {result[:80]}...")
            return ToolResult(status="success", text=result)
        except Exception as e:
            logger.error(f"Task subagent 执行失败: {e}")
            return ToolResult(status="error", error=f"Subagent 执行失败: {e}")

    def _run_subagent(self, description: str, prompt: str, subagent_type: str) -> str:
        # 1. 构建系统提示词
        role_prompt = _get_subagent_prompt(subagent_type)
        system_prompt = f"{role_prompt}\n\n# Task\n{description}"

        # 2. 构建过滤后的工具注册表
        filtered_registry = self._create_filtered_registry(subagent_type)

        # 3. 创建并运行 SubagentRunner
        runner = SubagentRunner(
            llm=self._llm,
            tool_registry=filtered_registry,
            system_prompt=system_prompt,
            project_root=self._project_root,
            max_steps=MAX_SUBAGENT_STEPS,
        )
        return runner.run(prompt)

    def _create_filtered_registry(self, subagent_type: str) -> ToolRegistry:
        """根据 subagent_type 创建过滤后的工具注册表（allow list）。"""
        allowed = TOOL_ACCESS.get(subagent_type, TOOL_ACCESS["general"])
        filtered = ToolRegistry()
        for tool_name in allowed:
            tool = self._parent_registry.get_tool(tool_name)
            if tool is not None:
                filtered.register_tool(tool)
        return filtered
