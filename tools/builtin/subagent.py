"""Subagent 工具 - 将子任务委派给独立的 subagent

参考 learn-claude-code s04 实现：
- 上下文隔离（全新 messages[]）
- 工具筛选（排除 todo_write 和 subagent）
- 摘要返回（只返回最终文本）
- 禁止递归（subagent 不能再派 subagent）
"""
import json
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
from tools.base import Tool, ToolResult, ToolParameter
from tools.registry import ToolRegistry
from core.context_engine.history_manager import HistoryManager
from core.context_engine.context_builder import ContextBuilder

logger = logging.getLogger(__name__)

SUBAGENT_SYSTEM_PROMPT = """你是一个编程 subagent。完成给定的任务，然后返回简洁的摘要。

工作原则：
1. 专注完成你的任务，不要做额外的事
2. 完成后用 1-3 句话总结你做了什么
3. 如果遇到错误，在摘要中说明

{tools}
"""

EXCLUDED_TOOLS = {"todo_write", "subagent"}
MAX_SUBAGENT_STEPS = 30


class SubagentTool(Tool):
    name = "subagent"
    description = "将子任务委派给独立的 subagent，拥有干净的上下文。subagent 共享文件系统但不共享对话历史。"
    parameters = [
        ToolParameter(name="task", type="string", description="要委派给 subagent 的任务描述", required=True),
    ]

    def __init__(self, project_root: Path, llm, parent_registry: ToolRegistry):
        super().__init__(
            name=self.name,
            description=self.description,
            project_root=project_root,
        )
        self._llm = llm

        # 筛选工具：排除 todo_write 和 subagent
        self._child_registry = ToolRegistry()
        for tool_name, tool in parent_registry._tools.items():
            if tool_name not in EXCLUDED_TOOLS:
                self._child_registry.register_tool(tool)

    def get_parameters(self) -> List[ToolParameter]:
        return self.parameters

    def run(self, params: Dict[str, Any]) -> ToolResult:
        task = params.get("task")
        if not task or not str(task).strip():
            return ToolResult(status="error", error="task 参数不能为空")

        logger.info(f"Subagent 启动: {task[:80]}...")

        try:
            result = self._run_subagent(str(task).strip())
            logger.info(f"Subagent 完成: {result[:80]}...")
            return ToolResult(status="success", text=result)
        except Exception as e:
            logger.error(f"Subagent 执行失败: {e}")
            return ToolResult(status="error", error=f"Subagent 执行失败: {e}")

    def _run_subagent(self, task: str) -> str:
        # 1. 独立的 history + context_builder
        history = HistoryManager()
        context_builder = ContextBuilder(
            tool_registry=self._child_registry,
            project_root=str(self._project_root),
            system_prompt_override=SUBAGENT_SYSTEM_PROMPT,
        )

        # 2. 独立的 ReAct 循环
        history.append_user(task)
        tools_schema = self._child_registry.get_openai_tools()

        for step in range(MAX_SUBAGENT_STEPS):
            messages = context_builder.build_messages(history.to_messages())
            raw_response = self._llm.invoke_raw(messages, tools=tools_schema, tool_choice="auto")

            response_text = self._extract_content(raw_response) or ""
            tool_calls = self._extract_tool_calls(raw_response)

            if tool_calls:
                history.append_assistant(content=str(response_text), tool_calls=tool_calls)
                for call in tool_calls:
                    tool_name = call["name"]
                    tool_call_id = call["id"]
                    tool_input, parse_err = self._ensure_json_input(call.get("arguments"))

                    if parse_err:
                        observation = json.dumps({
                            "status": "error",
                            "error": {"code": "INVALID_PARAM", "message": f"Tool arguments parse error: {parse_err}"},
                            "data": {},
                        }, ensure_ascii=False)
                    else:
                        observation = self._execute_tool(tool_name, tool_input)

                    history.append_tool(
                        tool_call_id=tool_call_id,
                        content=observation,
                        metadata={"tool_name": tool_name}
                    )
            else:
                return response_text

        return "subagent 达到最大步数"

    def _extract_content(self, raw_response) -> Optional[str]:
        if hasattr(raw_response, "choices"):
            content = raw_response.choices[0].message.content
        elif isinstance(raw_response, dict) and raw_response.get("choices"):
            content = raw_response["choices"][0]["message"].get("content")
        else:
            return None
        if isinstance(content, list):
            return "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return content

    def _extract_tool_calls(self, raw_response) -> list:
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

    def _ensure_json_input(self, raw) -> tuple:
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

    def _execute_tool(self, tool_name, tool_input):
        tool = self._child_registry.get_tool(tool_name)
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
