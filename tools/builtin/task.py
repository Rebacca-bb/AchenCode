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

# subagent 统一工具集（白名单，不区分类型）
# 不包含 bash（防止通过 shell 命令绕过文件写入限制）、write_file、edit_file
SUBAGENT_TOOLS = {
    "list_files", "glob", "grep",
    "read_file", "todo_write",
}

VALID_SUBAGENT_TYPES = {"general", "explore", "summary", "plan"}

MAX_SUBAGENT_STEPS = 30



# --Subagent prompt mapping--

def _get_subagent_prompt(subagent_type: str) -> str:
    _PROMPT_MAP = {
        "general": SUBAGENT_GENERAL_PROMPT,
        "explore": SUBAGENT_EXPLORE_PROMPT,
        "summary": SUBAGENT_SUMMARY_PROMPT,
        "plan": SUBAGENT_PLAN_PROMPT,
    }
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
        summary_timeout: int = 60,
    ):
        self.llm = llm
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.project_root = project_root
        self.max_steps = max_steps
        self.summary_timeout = summary_timeout
        self.messages: List[Dict[str, Any]] = []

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
            message = raw_response.choices[0].message
            response_text = message.content or ""
            tool_calls = message.tool_calls or []

            if tool_calls:
                # tool_calls 从 SDK 是 pydantic model，转 dict 后追加到 messages
                self.messages.append({
                    "role": "assistant",
                    "content": response_text,
                    "tool_calls": [tc.model_dump() for tc in tool_calls],
                })
                for call in tool_calls:
                    tool_name = call.function.name
                    tool_call_id = call.id
                    tool_input = json.loads(call.function.arguments)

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

        # 达到最大步数：生成摘要返回
        logger.warning(f"subagent 达到最大步数 ({self.max_steps})，生成摘要")
        summary = self._summarize()
        if summary:
            return f"subagent 达到最大步数 ({self.max_steps})\n\n## 进度摘要\n\n{summary}"
        return f"subagent 达到最大步数 ({self.max_steps})"

    def _summarize(self) -> Optional[str]:
        """用 LLM 对 subagent 累积的 messages 生成摘要。"""
        from core.context_engine.summary_compressor import (
            SummaryCompressor,
            _serialize_messages_for_summary,
        )

        if not self.messages:
            return None

        conversation_text = _serialize_messages_for_summary(self.messages)
        prompt_messages = [
            {
                "role": "user",
                "content": (
                    "请对这个 subagent 的执行过程生成简短摘要，包括：\n"
                    "1. 已完成的步骤\n"
                    "2. 发现的关键信息\n"
                    "3. 尚未完成的工作\n\n"
                    f"---\n\n{conversation_text}"
                ),
            }
        ]

        try:
            from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self.llm.invoke, prompt_messages)
                result = future.result(timeout=self.summary_timeout)
                return result if result else None
        except Exception as e:
            logger.warning(f"subagent 摘要生成失败: {e}")
            return None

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

    def __init__(self, project_root: Path, llm, parent_registry: ToolRegistry, config=None):
        super().__init__(
            name=self.name,
            description=task_prompt,
            project_root=project_root,
        )
        self._llm = llm
        self._parent_registry = parent_registry
        self._config = config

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
        filtered_registry = self._create_filtered_registry()

        # 3. 创建并运行 SubagentRunner
        summary_timeout = self._config.summary_timeout if self._config else 60
        runner = SubagentRunner(
            llm=self._llm,
            tool_registry=filtered_registry,
            system_prompt=system_prompt,
            project_root=self._project_root,
            max_steps=MAX_SUBAGENT_STEPS,
            summary_timeout=summary_timeout,
        )
        return runner.run(prompt)

    def _create_filtered_registry(self) -> ToolRegistry:
        """创建过滤后的工具注册表（统一白名单）。"""
        filtered = ToolRegistry()
        for tool_name in SUBAGENT_TOOLS:
            tool = self._parent_registry.get_tool(tool_name)
            if tool is not None:
                filtered.register_tool(tool)
        return filtered
