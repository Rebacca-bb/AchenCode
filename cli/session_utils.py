"""Session 工具函数"""

import logging
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from session.transcript import TranscriptWriter

logger = logging.getLogger(__name__)

SESSION_MAX_AGE_DAYS = 30


def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"


def cleanup_old_sessions(sessions_dir: Path, max_age_days: int = SESSION_MAX_AGE_DAYS) -> int:
    """清理超过 max_age_days 天的旧 session 目录

    Returns:
        删除的目录数量
    """
    if not sessions_dir.exists():
        return 0

    cutoff = datetime.now() - timedelta(days=max_age_days)
    removed = 0

    for session_dir in sessions_dir.iterdir():
        if not session_dir.is_dir():
            continue
        # session_id 格式: YYYYMMDD_HHMMSS_hash
        try:
            dir_name = session_dir.name
            date_str = dir_name[:8]  # YYYYMMDD
            dir_date = datetime.strptime(date_str, "%Y%m%d")
            if dir_date < cutoff:
                shutil.rmtree(session_dir)
                removed += 1
        except (ValueError, IndexError):
            continue

    if removed > 0:
        logger.info(f"清理了 {removed} 个超过 {max_age_days} 天的旧 session")
    return removed


def switch_session(agent, transcript_writer: TranscriptWriter,
                    current_session_id: str, new_session_id: str,
                    new_transcript_path: Path) -> TranscriptWriter:
    """切换到指定 session：创建新 TranscriptWriter，更新 agent 和回调

    Returns:
        新的 TranscriptWriter
    """
    new_writer = TranscriptWriter(file_path=new_transcript_path)
    agent.history_manager.set_on_append(new_writer.append)
    return new_writer


def switch_to_new_session(agent, transcript_writer: TranscriptWriter,
                           current_session_id: str,
                           sessions_dir: Path) -> tuple[str, TranscriptWriter]:
    """切换到新的空 session

    Returns:
        (new_session_id, new_transcript_writer)
    """
    new_id = generate_session_id()
    new_path = sessions_dir / new_id / "messages.jsonl"
    new_writer = switch_session(agent, transcript_writer, current_session_id, new_id, new_path)
    return new_id, new_writer
