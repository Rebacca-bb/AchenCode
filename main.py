"""AchenCode CLI 入口"""

import argparse
import logging
import os
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 确保能找到 .env
if (Path(PROJECT_ROOT) / ".env").exists():
    from dotenv import load_dotenv
    load_dotenv(Path(PROJECT_ROOT) / ".env")

from core.config import Config
from core.llm import HelloAgentsLLM
from core.exceptions import HelloAgentsException
from agents.achen_code import AchenCode
from session.transcript import TranscriptWriter
from session.transcript_reader import read_messages, format_message_list
from cli.session_utils import generate_session_id, switch_to_new_session, switch_session, cleanup_old_sessions
from prompts.agents_prompts.init_prompt import CODE_LAW_GENERATION_PROMPT
from datetime import datetime
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

# UI
from ui.console import get_console
from ui.components import (
    render_banner, render_step_line, render_tool_panel,
    render_response_panel, render_error_panel,
    render_success, render_failure, render_help_table,
    render_status_panel, render_skills_table,
)
from ui.formatter import format_summary

# 日志写入文件
log_dir = Path(PROJECT_ROOT) / "memory" / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
_log_file = log_dir / f"achencode_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(_log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stderr),
    ],
)
for handler in logging.root.handlers:
    if isinstance(handler, logging.FileHandler):
        handler.setLevel(logging.INFO)
    elif isinstance(handler, logging.StreamHandler):
        handler.setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

console = get_console()


class RichAchenCode(AchenCode):
    """带 Rich UI 的 AchenCode 子类"""

    def _console(self, event: dict) -> None:
        """重写 _console，用 Rich 渲染"""
        etype = event.get("type", "")
        if etype == "step":
            render_step_line(event["step"], event["max_steps"])
        elif etype == "tool":
            name = event["name"]
            tool_input = event.get("input", {})
            result = event.get("result", "")
            summary = format_summary(name, tool_input, result)
            render_tool_panel(name, summary)
        elif etype == "error":
            render_error_panel(event["name"], event.get("message", "unknown"))
        elif etype == "response":
            render_response_panel(event["text"])


def main():
    parser = argparse.ArgumentParser(description="AchenCode - AI 编程代理")
    parser.add_argument("--name", default="achen", help="agent 名称")
    parser.add_argument("--system", default=None, help="系统提示词（覆盖默认）")
    parser.add_argument("--provider", default=None, help="LLM 提供商（覆盖 LLM_PROVIDER）")
    parser.add_argument("--model", default=None, help="模型名称（覆盖 LLM_MODEL_ID）")
    parser.add_argument("--api-key", default=None, help="API 密钥（覆盖 LLM_API_KEY）")
    parser.add_argument("--base-url", default=None, help="API 基础 URL（覆盖 LLM_BASE_URL）")
    parser.add_argument("--temperature", type=float, default=None, help="温度参数（覆盖 TEMPERATURE）")

    args = parser.parse_args()

    try:
        # 1. 加载配置
        config = Config.from_env()

        # 2. 初始化 LLM
        try:
            llm = HelloAgentsLLM(
                model=args.model,
                api_key=args.api_key,
                base_url=args.base_url,
                provider=args.provider,
                temperature=args.temperature if args.temperature is not None else config.temperature,
            )
            logger.info(f"LLM 初始化成功: {llm.provider}/{llm.model}")
        except Exception as e:
            logger.error(f"LLM 初始化失败: {e}")
            sys.exit(1)

        # 3. 创建 TranscriptWriter
        sessions_dir = Path(PROJECT_ROOT) / "memory" / "session"
        sessions_dir.mkdir(parents=True, exist_ok=True)
        cleanup_old_sessions(sessions_dir)
        session_id = generate_session_id()
        transcript_path = sessions_dir / session_id / "messages.jsonl"
        transcript_writer = TranscriptWriter(file_path=transcript_path)
        logger.info(f"Session: {session_id}, transcript: {transcript_path}")

        # 4. 创建 Agent（使用 Rich 子类）
        agent = RichAchenCode(
            name=args.name,
            llm=llm,
            config=config,
            project_root=PROJECT_ROOT,
            system_prompt=args.system,
            on_append=transcript_writer.append,
        )
        logger.info(f"Agent 初始化完成: {agent.name}")

        # 5. PromptSession
        prompt_session = PromptSession(
            history=FileHistory(str(Path(PROJECT_ROOT) / ".chat_history"))
        )

        # 6. 会话状态（可变，供 slash 命令修改）
        state = {
            "session_id": session_id,
            "transcript_writer": transcript_writer,
        }

        # 7. Banner
        render_banner(
            model=llm.model,
            provider=llm.provider,
            project="~" + os.path.basename(PROJECT_ROOT),
            session_id=session_id,
        )

        # 8. 交互式模式
        while True:
            try:
                user_input = prompt_session.prompt("\u276f ").strip()

                if not user_input:
                    continue

                # Slash 命令
                if user_input.startswith("/"):
                    cmd = user_input.strip()
                    cmd_name = cmd.split()[0].lower() if cmd.split() else cmd.lower()

                    if cmd_name in ("/quit", "/q", "/exit"):
                        console.print("\n再见！\n")
                        break
                    elif cmd_name == "/help":
                        render_help_table([
                            ("/help", "显示所有可用命令"),
                            ("/init", "生成项目规则文件 CODE_LAW.md"),
                            ("/status", "显示当前状态"),
                            ("/skills", "列出所有可用技能"),
                            ("/compact", "手动触发上下文压缩"),
                            ("/clear", "清空当前会话"),
                            ("/rollback", "回退到历史消息点"),
                            ("/resume", "恢复到历史 session"),
                            ("/quit, /q", "退出"),
                        ])
                    elif cmd_name == "/status":
                        hm = agent.history_manager
                        render_status_panel(
                            llm_provider=config.llm_provider,
                            llm_model_id=config.llm_model_id,
                            session_id=state["session_id"],
                            message_count=len(hm),
                            token_estimate=hm.estimate_tokens(),
                        )
                    elif cmd_name == "/skills":
                        skills = agent.skill_loader.get_all_skills()
                        render_skills_table(skills)
                    elif cmd_name == "/compact":
                        hm = agent.history_manager
                        if len(hm) == 0:
                            render_failure("当前没有消息，无需压缩。")
                        else:
                            console.print("正在生成摘要...", style="warning")
                            success = agent.manual_compact()
                            if success:
                                render_success(f"压缩完成。当前消息数: {len(hm)}")
                            else:
                                render_failure("压缩失败（摘要生成超时或出错）")
                    elif cmd_name == "/clear":
                        agent.history_manager.clear()
                        new_id, new_writer = switch_to_new_session(
                            agent, state["transcript_writer"],
                            state["session_id"], sessions_dir,
                        )
                        state["session_id"] = new_id
                        state["transcript_writer"] = new_writer
                        render_success(f"会话已清空，新 session: {new_id}")
                    elif cmd_name == "/rollback":
                        _handle_rollback(agent, state, sessions_dir)
                    elif cmd_name == "/resume":
                        _handle_resume(agent, state, sessions_dir)
                    elif cmd_name == "/init":
                        code_law_path = Path(PROJECT_ROOT) / "CODE_LAW.md"
                        if code_law_path.exists():
                            console.print("[warning]CODE_LAW.md 已存在。[/warning]")
                            render_help_table([
                                ("/help", "显示所有可用命令"),
                                ("/init", "生成项目规则文件 CODE_LAW.md"),
                                ("/status", "显示当前状态"),
                                ("/skills", "列出所有可用技能"),
                                ("/compact", "手动触发上下文压缩"),
                                ("/clear", "清空当前会话"),
                                ("/rollback", "回退到历史消息点"),
                                ("/resume", "恢复到历史 session"),
                                ("/quit, /q", "退出"),
                            ])
                        else:
                            console.print("正在分析项目并生成 CODE_LAW.md...", style="info")
                            enhanced_input = (
                                CODE_LAW_GENERATION_PROMPT
                                + "\n\n请使用 list_files、glob、grep、read_file 等工具探索项目，"
                                f"然后使用 write_file 工具将 CODE_LAW.md 写到 {PROJECT_ROOT}。"
                            )
                            agent.run(enhanced_input)
                            if code_law_path.exists():
                                render_success("CODE_LAW.md 生成成功。")
                            else:
                                render_failure("CODE_LAW.md 生成失败。")
                    else:
                        render_failure(f"未知命令: {user_input}")
                    continue

                # 执行 Agent 任务
                logger.info(f"用户输入: {user_input[:60]}...")
                agent.run(user_input)

            except KeyboardInterrupt:
                console.print("\n再见！\n")
                break
            except HelloAgentsException as e:
                render_failure(str(e))
            except Exception as e:
                logger.exception("未预期的错误")
                render_failure(f"未预期的错误: {e}")

    except HelloAgentsException as e:
        render_failure(str(e))
        sys.exit(1)


def _handle_rollback(agent, state: dict, sessions_dir: Path) -> None:
    """处理 /rollback 命令"""
    transcript_writer = state["transcript_writer"]
    session_id = state["session_id"]

    messages = read_messages(transcript_writer.file_path)
    if not messages:
        render_failure("当前 session 没有消息。")
        return

    console.print(f"当前 session: {session_id} ({len(messages)} 条消息)")
    console.print(format_message_list(messages))
    try:
        choice = input("输入行号回退（0 取消）: ").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("已取消。")
        return

    try:
        line_num = int(choice)
    except ValueError:
        render_failure("无效输入。")
        return

    if line_num <= 0:
        console.print("已取消。")
        return
    if line_num > len(messages):
        render_failure(f"无效行号，最大为 {len(messages)}。")
        return

    agent.history_manager.rebuild(messages[:line_num])
    new_id, new_writer = switch_to_new_session(
        agent, transcript_writer, session_id, sessions_dir,
    )
    state["session_id"] = new_id
    state["transcript_writer"] = new_writer
    render_success(f"已回退到第 {line_num} 条消息。新 session: {new_id}")


def _handle_resume(agent, state: dict, sessions_dir: Path) -> None:
    """处理 /resume 命令"""
    transcript_writer = state["transcript_writer"]
    session_id = state["session_id"]

    if not sessions_dir.exists():
        render_failure("没有历史 session。")
        return

    session_dirs = sorted(
        [d for d in sessions_dir.iterdir() if d.is_dir()],
        key=lambda d: d.name,
        reverse=True,
    )
    session_dirs = [d for d in session_dirs if d.name != session_id]
    if not session_dirs:
        render_failure("没有其他历史 session。")
        return

    choices = []
    for session_dir in session_dirs:
        jsonl_path = session_dir / "messages.jsonl"
        messages = read_messages(jsonl_path)
        last_msg = ""
        if messages:
            last_msg = messages[-1].content[:40].replace("\n", " ")
            if len(messages[-1].content) > 40:
                last_msg += "..."
        choices.append((session_dir.name, len(messages), last_msg, jsonl_path))

    console.print("选择要恢复的 session（最新在前）：")
    for i, (sid, count, last, _) in enumerate(choices):
        console.print(f"  {i + 1}. {sid}  ({count}条)  最后: {last}")
    try:
        choice = input("输入序号恢复（0 取消）: ").strip()
    except (EOFError, KeyboardInterrupt):
        console.print("已取消。")
        return

    try:
        idx = int(choice) - 1
    except ValueError:
        render_failure("无效输入。")
        return
    if idx < 0:
        console.print("已取消。")
        return
    if idx >= len(choices):
        render_failure(f"无效序号，最大为 {len(choices)}。")
        return

    sid, _, _, jsonl_path = choices[idx]
    messages = read_messages(jsonl_path)

    agent.history_manager.rebuild(messages)
    new_writer = switch_session(agent, transcript_writer, session_id, sid, jsonl_path)
    state["session_id"] = sid
    state["transcript_writer"] = new_writer
    render_success(f"已恢复到 session: {sid}（{len(messages)} 条消息）")


if __name__ == "__main__":
    main()
