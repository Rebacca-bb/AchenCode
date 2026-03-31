"""消息系统"""

from typing import Optional, Dict, Any, Literal
from datetime import datetime
from pydantic import BaseModel

MessageRole = Literal["user", "assistant", "summary", "tool", "system"]


class Message(BaseModel):
    """消息类"""

    content: str
    role: MessageRole
    timestamp: datetime = None
    metadata: Optional[Dict[str, Any]] = None

    def __init__(self, content: str, role: MessageRole, **kwargs):
        timestamp = kwargs.get('timestamp', datetime.now())
        metadata = kwargs.get('metadata')
        super().__init__(
            content=content,
            role=role,
            timestamp=timestamp,
            metadata=metadata
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式（OpenAI API 格式）"""
        result = {
            "role": self.role,
            "content": self.content
        }

        if not self.metadata:
            return result

        # tool_calls 已是 OpenAI 标准格式，直接透传
        if "tool_calls" in self.metadata:
            result["tool_calls"] = self.metadata["tool_calls"]

        # 如果是 tool 消息，添加 tool_call_id
        if self.role == "tool" and "tool_call_id" in self.metadata:
            result["tool_call_id"] = self.metadata["tool_call_id"]

        return result

    def __str__(self) -> str:
        return f"[{self.role}] {self.content}"
