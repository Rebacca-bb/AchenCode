"""AchenCode CLI 入口"""

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Optional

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
from datetime import datetime
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

from cli.slash_commands import SlashContext, dispatch

# 导入所有命令（触发 register）
import cli.commands.help_cmd      # noqa: F401
import cli.commands.status_cmd     # noqa: F401
import cli.commands.skills_cmd     # noqa: F401
import cli.commands.compact_cmd    # noqa: F401
import cli.commands.rollback_cmd   # noqa: F401
import cli.commands.resume_cmd     # noqa: F401
import cli.commands.clear_cmd      # noqa: F401
import cli.commands.quit_cmd       # noqa: F401

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def print_banner():
    """打印启动横幅"""
    print("\n" + "="*60)
    print("🤖 AchenCode - 交互式编程助手")
    print("="*60)
    print("\n输入你的任务，输入 /help 查看命令\n")


def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"


def main():
    parser = argparse.ArgumentParser(description="AchenCode - AI 编程代理")

    # Agent 配置
    parser.add_argument("--name", default="achen", help="agent 名称")
    parser.add_argument("--system", default=None, help="系统提示词（覆盖默认）")

    # LLM 配置（支持覆盖环境变量）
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
        session_id = generate_session_id()
        transcript_path = sessions_dir / session_id / "messages.jsonl"
        transcript_writer = TranscriptWriter(file_path=transcript_path)
        logger.info(f"Session: {session_id}, transcript: {transcript_path}")

        # 4. 创建 Agent
        agent = AchenCode(
            name=args.name,
            llm=llm,
            config=config,
            project_root=PROJECT_ROOT,
            system_prompt=args.system,
            on_append=transcript_writer.append,
        )
        logger.info(f"Agent 初始化完成: {agent.name}")

        # 5. 创建 SlashContext 和 PromptSession
        slash_ctx = SlashContext(
            agent=agent,
            config=config,
            session_id=session_id,
            transcript_writer=transcript_writer,
            sessions_dir=sessions_dir,
        )

        prompt_session = PromptSession(
            history=FileHistory(str(Path(PROJECT_ROOT) / ".chat_history"))
        )

        # 6. 交互式模式
        print_banner()

        while True:
            try:
                user_input = prompt_session.prompt(">>> ").strip()

                if not user_input:
                    continue

                # Slash 命令分派
                if dispatch(user_input, slash_ctx):
                    continue

                # 执行 Agent 任务
                logger.info(f"用户输入: {user_input[:60]}...")
                result = agent.run(user_input)

                print(f"\n{'='*60}")
                print("✅ 完成")
                print(f"{'='*60}")
                print(f"\n{result}\n")

            except KeyboardInterrupt:
                print("\n\n👋 再见！\n")
                break
            except HelloAgentsException as e:
                print(f"\n❌ 错误: {e}\n")
            except Exception as e:
                logger.exception("未预期的错误")
                print(f"\n❌ 未预期的错误: {e}\n")

    except HelloAgentsException as e:
        print(f"\n❌ 错误: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
