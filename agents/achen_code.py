"""AchenCode - 主 Agent"""
import json
import logging
from typing import Optional, Callable
from pathlib import Path
from core.agent import Agent
from tools.registry import ToolRegistry
from tools.builtin.bash import BashTool
from tools.builtin.read_file import ReadFileTool
from tools.builtin.write_file import WriteFileTool
from tools.builtin.edit_file import EditFileTool
from tools.builtin.task import TaskTool
from tools.builtin.todo_write import TodoWriteTool
from tools.builtin.skill import SkillTool
from tools.builtin.list_files import ListFilesTool
from tools.builtin.glob import GlobTool
from tools.builtin.grep import GrepTool
from core.skills.skill_loader import SkillLoader
from core.context_engine.context_builder import ContextBuilder
from core.context_engine.history_manager import HistoryManager
from core.context_engine.summary_compressor import SummaryCompressor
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
        system_prompt: Optional[str] = None,
        on_append: Optional[Callable] = None,
    ):
        super().__init__(name=name, llm=llm, system_prompt=system_prompt, config=config)
        self.project_root = Path(project_root)
        self.max_steps = config.max_steps

        # 1. 创建 TodoWriteTool
        self.todo_write = TodoWriteTool(project_root=self.project_root)

        # 2. 初始化 SkillLoader
        self.skill_loader = SkillLoader(skills_dir=self.project_root / "skills")

        # 3. 初始化历史管理器
        self.history_manager = HistoryManager(on_append=on_append)

        # 3.5 初始化摘要生成器（上下文压缩用）
        self.summary_compressor = SummaryCompressor(llm=self.llm, config=config)
        self._compact_tool_keep = 3  # micro-compact 保留最近 3 个 tool 消息

        # 4. 注册工具
        self.tool_registry = self._register_builtin_tools(project_root, llm=self.llm)

        # 5. 初始化上下文构建器
        self.context_builder = ContextBuilder(
            tool_registry=self.tool_registry,
            project_root=str(project_root),
            system_prompt_override=system_prompt,
            skills_prompt=self.skill_loader.get_skill_list_text(),
        )

        logger.info(f"AchenCode 初始化完成，项目根目录: {self.project_root}")

    def _console(self, event: dict) -> None:
        """可被子类重写的输出 hook。默认空实现。"""
        pass

    def manual_compact(self) -> bool:
        """手动触发上下文压缩（/compact 命令用）"""
        history_dicts = self.history_manager.to_messages()
        summary = self.summary_compressor.compress(history_dicts)
        if summary:
            self.history_manager.auto_compact(summary=summary)
            return True
        return False

    def _register_builtin_tools(self, project_root: Path, llm: HelloAgentsLLM) -> ToolRegistry:
        """注册内置工具"""
        registry = ToolRegistry()
        registry.register_tool(BashTool(project_root=project_root))
        registry.register_tool(ReadFileTool(project_root=project_root))
        registry.register_tool(WriteFileTool(project_root=project_root))
        registry.register_tool(EditFileTool(project_root=project_root))
        registry.register_tool(self.todo_write)
        registry.register_tool(TaskTool(
            project_root=project_root,
            llm=llm,
            parent_registry=registry,
            config=self.config,
        ))
        registry.register_tool(SkillTool(
            project_root=project_root,
            skill_loader=self.skill_loader,
        ))
        registry.register_tool(ListFilesTool(project_root=project_root))
        registry.register_tool(GlobTool(project_root=project_root))
        registry.register_tool(GrepTool(project_root=project_root))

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
            self._console({"type": "step", "step": step, "max_steps": self.max_steps})

            # Nag 提醒：超过 3 步未更新 todo 且有待办时注入提醒
            if self._steps_since_todo_update >= 3 and self.todo_write.has_pending():
                self.history_manager.append_user(
                    "<todo_reminder>你有未完成的待办事项，请更新进度。</todo_reminder>"
                )
                self._steps_since_todo_update = 0
                logger.info("注入 todo nag 提醒")

            # 构建 messages 列表（micro-compact：压缩旧 tool 消息）
            messages = self.context_builder.build_messages(
                self.history_manager.to_messages(compact_tool_keep=self._compact_tool_keep)
            )
            # 调用 LLM
            raw_response = self.llm.invoke_raw(messages, tools=tools_schema, tool_choice="auto")
            message = raw_response.choices[0].message
            response_text = message.content or ""
            tool_calls = message.tool_calls or []

            logger.debug(f"LLM 响应: text={len(response_text)} chars, tool_calls={len(tool_calls)}")

            # Auto-compact：token 超阈值时触发压缩
            estimated = self.history_manager.estimate_tokens()
            threshold = int(self.config.context_window * self.config.compression_threshold)
            if estimated >= threshold and len(self.history_manager) >= 3:
                logger.info(f"auto-compact 触发 (tokens≈{estimated} >= {threshold})，生成摘要...")
                history_dicts = self.history_manager.to_messages()
                summary = self.summary_compressor.compress(history_dicts)
                if summary:
                    self.history_manager.auto_compact(summary=summary)
                    logger.info("auto-compact 完成，历史已替换为摘要")
                else:
                    logger.warning("auto-compact 摘要生成失败，跳过压缩")

            # 有工具调用：执行工具
            if tool_calls:
                # 添加助手消息到历史（含 tool_calls）
                self.history_manager.append_assistant(
                    content=response_text,
                    tool_calls=tool_calls,
                    metadata={"step": step}
                )

                # 执行每个工具调用
                for call in tool_calls:
                    fn = call.function
                    tool_name = fn.name
                    tool_call_id = call.id
                    tool_input = json.loads(fn.arguments)

                    observation = self._execute_tool(tool_name, tool_input)

                    # UI 输出 hook
                    try:
                        obs_data = json.loads(observation)
                        if obs_data.get("status") == "error":
                            err_msg = obs_data.get("error", {}).get("message", "unknown")
                            self._console({"type": "error", "name": tool_name, "message": err_msg})
                        else:
                            self._console({"type": "tool", "name": tool_name, "input": tool_input, "result": observation})
                    except (json.JSONDecodeError, TypeError):
                        self._console({"type": "tool", "name": tool_name, "input": tool_input, "result": observation})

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
                self._console({"type": "response", "text": response_text})
                return response_text

        self._console({"type": "response", "text": "达到最大步数"})
        return "达到最大步数"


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
