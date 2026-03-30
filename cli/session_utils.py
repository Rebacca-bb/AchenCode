"""Session 工具函数（slash 命令共享）"""

from datetime import datetime
from pathlib import Path
from session.transcript import TranscriptWriter
from cli.slash_commands import SlashContext


def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"


def switch_session(context: SlashContext, session_id: str, transcript_path: Path) -> None:
    """切换到指定 session：创建 TranscriptWriter，更新 context 和 on_append"""
    new_writer = TranscriptWriter(file_path=transcript_path)
    context.transcript_writer = new_writer
    context.session_id = session_id
    context.agent.history_manager.set_on_append(new_writer.append)


def switch_to_new_session(context: SlashContext) -> str:
    """切换到新的空 session，返回新 session_id"""
    new_id = generate_session_id()
    transcript_path = context.sessions_dir / new_id / "messages.jsonl"
    switch_session(context, new_id, transcript_path)
    return new_id
