"""对话 transcript 持久化

将对话消息实时追加写入 JSONL 文件。
"""

import json
from pathlib import Path
from core.message import Message


def _safe_serialize(obj):
    """将 SDK 对象（pydantic model 等）转为可 JSON 序列化的 dict"""
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if hasattr(obj, "__dict__"):
        return vars(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


class TranscriptWriter:
    """JSONL 文件追加写入器"""

    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, message: Message) -> None:
        """追加一条消息到 JSONL"""
        line = message.to_dict()
        line["timestamp"] = message.timestamp.isoformat()
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, default=_safe_serialize) + "\n")
