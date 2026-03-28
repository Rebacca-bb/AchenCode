"""AchenCode - 主 Agent"""
import json
import logging
from typing import Optional
from pathlib import Path
from core.agent import Agent
from tools.registry import ToolRegistry
from tools.builtin.bash import BashTool
from tools.builtin.read_file import ReadFileTool
from tools.builtin.write_file import WriteFileTool
from tools.builtin.edit_file import EditFileTool
from tools.builtin.subagent import SubagentTool
from tools.builtin.todo_manager import TodoManager
from tools.builtin.todo_write import TodoWriteTool
from core.context_engine.context_builder import ContextBuilder
from core.context_engine.history_manager import HistoryManager
from core.llm import HelloAgentsLLM
from core.config import Config

logger = logging.getLogger(__name__)


class AchenCode(Agent):
    """
    AchenCode 主 Agent

    专门用于编程任务的智能体
    """

    def __init__(
        self,
        name: str,
        llm: HelloAgentsLLM,
        project_root: Path,
        config: Optional[Config] = None,
        system_prompt: Optional[str] = None
    ):
        super().__init__(name=name, llm=llm, system_prompt=system_prompt, config=config)
        self.project_root = project_root
        self.max_steps = config.max_steps

        # 1. 创建 TodoManager
        self.todo_manager = TodoManager()

        # 2. 初始化历史管理器
        self.history_manager = HistoryManager()

        # 3. 注册工具
        self.tool_registry = self._register_builtin_tools(project_root, llm=self.llm)

        # 4. 初始化上下文构建器
        self.context_builder = ContextBuilder(
            tool_registry=self.tool_registry,
            project_root=str(project_root),
            system_prompt_override=system_prompt,
        )

        logger.info(f"AchenCode 初始化完成，项目根目录: {self.project_root}")

    def _register_builtin_tools(self, project_root: Path, llm: HelloAgentsLLM) -> ToolRegistry:
        """注册内置工具"""
        registry = ToolRegistry()
        registry.register_tool(BashTool(project_root=project_root))
        registry.register_tool(ReadFileTool(project_root=project_root))
        registry.register_tool(WriteFileTool(project_root=project_root))
        registry.register_tool(EditFileTool(project_root=project_root))
        registry.register_tool(TodoWriteTool(todo_manager=self.todo_manager))
        registry.register_tool(SubagentTool(
            project_root=project_root,
            llm=llm,
            parent_registry=registry,
        ))

        logger.info(f"已注册 {len(registry._tools)} 个内置工具")
        return registry

    def run(self, input_text: str) -> str:
        """执行主任务循环"""
        logger.info(f"\n{'=' * 60}")
        logger.info(f"🤖 AchenCode 开始任务: {input_text[:60]}...")
        logger.info(f"{'=' * 60}\n")

        try:
            result = self._react_loop(input_text)
            logger.info(f"\n{'=' * 60}")
            logger.info(f"✅ 任务完成")
            logger.info(f"{'=' * 60}\n")
            return result
        except Exception as e:
            logger.error(f"\n{'=' * 60}")
            logger.error(f"❌ 任务失败: {str(e)}")
            logger.error(f"{'=' * 60}\n")
            raise

    # =========================================================================
    # ReAct Core（Message List 自然累积模式）
    # =========================================================================

    def _react_loop(self, pending_input: str) -> str:
        """
        ReAct 循环（Message List 模式）

        每步：
        1. 构建 messages = system + history(user/assistant/tool)
        2. 调用 LLM
        3. 若有工具调用：执行工具，结果追加到 history，继续循环
        4. 若无工具调用：返回最终文本
        """
        self.history_manager.append_user(pending_input)

        self._steps_since_todo_update = 0
        tools_schema = self.tool_registry.get_openai_tools()

        for step in range(1, self.max_steps + 1):
            logger.info(f"--- Step {step}/{self.max_steps} ---")

            # Nag 提醒：超过 3 步未更新 todo 且有待办时注入提醒
            if self._steps_since_todo_update >= 3 and self.todo_manager.has_pending():
                self.history_manager.append_user(
                    "<todo_reminder>你有未完成的待办事项，请更新进度。</todo_reminder>"
                )
                self._steps_since_todo_update = 0
                logger.info("注入 todo nag 提醒")

            # 构建 messages 列表
            messages = self.context_builder.build_messages(
                self.history_manager.to_messages()
            )
            # 调用 LLM
            raw_response = self.llm.invoke_raw(messages, tools=tools_schema, tool_choice="auto")
            response_text = self._extract_content(raw_response) or ""
            tool_calls = self._extract_tool_calls(raw_response)

            logger.debug(f"LLM 响应: text={len(response_text)} chars, tool_calls={len(tool_calls)}")

            # 有工具调用：执行工具
            if tool_calls:
                # 添加助手消息到历史（含 tool_calls）
                self.history_manager.append_assistant(
                    content=str(response_text),
                    tool_calls=tool_calls,
                    metadata={"step": step}
                )

                # 执行每个工具调用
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

                    self.history_manager.append_tool(
                        tool_call_id=tool_call_id,
                        content=observation,
                        metadata={"tool_name": tool_name}
                    )
                    logger.info(f"执行工具: {tool_name}")
                    # 更新 nag 计数器
                    if tool_name == "todo_write":
                        self._steps_since_todo_update = 0
                    else:
                        self._steps_since_todo_update += 1
            else:
                # 无工具调用：返回最终结果
                self.history_manager.append_assistant(
                    content=response_text,
                    metadata={"step": step}
                )
                return response_text

        return "达到最大步数"

    def _extract_content(self, raw_response) -> Optional[str]:
        """从原始响应中提取文本内容"""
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
        """从原始响应中提取工具调用"""
        def _get_attr(obj, key: str):
            if obj is None:
                return None
            if isinstance(obj, dict):
                return obj.get(key)
            return getattr(obj, key, None)

        choices = _get_attr(raw_response, "choices")
        if not choices:
            return []

        choice = choices[0]
        message = _get_attr(choice, "message")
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
        """确保输入是 JSON 格式"""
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
        """执行单个工具"""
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
