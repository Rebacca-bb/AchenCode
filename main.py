"""AchenCode CLI 入口

"""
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
from datetime import datetime
from session.transcript import TranscriptWriter

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def print_banner():
    """打印启动横幅"""
    print("\n" + "="*60)
    print("🤖 AchenCode - 交互式编程助手")
    print("="*60)
    print("\n输入你的任务，输入 'q' 或 'exit' 退出\n")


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

    # Session 配置
    parser.add_argument("--session-id", default=None, help="恢复历史 session ID")

    args = parser.parse_args()

    try:
        # ========================================================================
        # 1. 加载配置
        # ========================================================================
        config = Config.from_env()

        # ========================================================================
        # 2. 初始化 LLM（支持参数覆盖）
        # ========================================================================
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

        # ========================================================================
        # 3. 创建 TranscriptWriter（对话持久化）
        # ========================================================================
        sessions_dir = Path(PROJECT_ROOT) / "memory" / "session"
        session_id = args.session_id or generate_session_id()
        transcript_path = sessions_dir / session_id / "messages.jsonl"
        transcript_writer = TranscriptWriter(file_path=transcript_path)
        logger.info(f"Session: {session_id}, transcript: {transcript_path}")

        # ========================================================================
        # 4. 创建 Agent
        # ========================================================================
        agent = AchenCode(
            name=args.name,
            llm=llm,
            config=config,
            project_root=PROJECT_ROOT,
            system_prompt=args.system,
            on_append=transcript_writer.append,
        )
        logger.info(f"Agent 初始化完成: {agent.name}")

        # ========================================================================
        # 5. 交互式模式
        # ========================================================================
        print_banner()

        while True:
            try:
                user_input = input(">>> ").strip()

                if not user_input:
                    continue

                if user_input.lower() in ['q', 'exit', 'quit']:
                    print("\n👋 再见！\n")
                    break

                # 执行任务
                logger.info(f"用户输入: {user_input[:60]}...")
                result = agent.run(user_input)

                # 显示结果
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
