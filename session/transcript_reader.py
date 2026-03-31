"""JSONL transcript 读取器"""

import json
from datetime import datetime
from pathlib import Path
from typing import List
from core.message import Message


def read_messages(file_path: Path) -> List[Message]:
    """从 JSONL 文件读取所有消息为 Message 对象列表"""
    messages = []
    if not file_path.exists():
        return messages

    for line in file_path.read_text(encoding="utf-8").strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        data = json.loads(line)

        # 解析时间戳
        ts = None
        if "timestamp" in data:
            try:
                ts = datetime.fromisoformat(data["timestamp"])
            except (ValueError, TypeError):
                pass

        # 从展平字段重建 metadata
        metadata = {}
        if "tool_call_id" in data:
            metadata["tool_call_id"] = data["tool_call_id"]
        if "tool_calls" in data:
            metadata["tool_calls"] = data["tool_calls"]

        msg = Message(
            content=data.get("content", ""),
            role=data.get("role", "user"),
            metadata=metadata if metadata else None,
            timestamp=ts,
        )
        messages.append(msg)
    return messages


def format_message_list(messages: List[Message]) -> str:
    """格式化消息列表为可显示的文本"""
    lines = []
    for i, msg in enumerate(messages, 1):
        ts = msg.timestamp.strftime("%H:%M:%S") if msg.timestamp else "??:??:??"
        content_preview = msg.content[:50].replace("\n", " ")
        if len(msg.content) > 50:
            content_preview += "..."
        role = msg.role
        lines.append(f"  {i:>3}. [{role:<10}] {ts}  {content_preview}")
    return "\n".join(lines)
