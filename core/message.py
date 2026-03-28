"""消息系统"""

import json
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

        # 如果有 tool_calls metadata，转换为 OpenAI 格式
        if "tool_calls" in self.metadata:
            tool_calls = self.metadata["tool_calls"]
            formatted_calls = []
            for call in tool_calls:
                # 已经是完整格式（有 type 和 function）
                if "type" in call and "function" in call:
                    formatted_calls.append(call)
                # 简化格式（有 name 和 arguments），转换为完整格式
                elif "name" in call and "arguments" in call:
                    call_id = call["id"]
                    arguments = call["arguments"]
                    args_str = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False)
                    formatted_calls.append({
                        "id": call_id,
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": args_str
                        }
                    })
            if formatted_calls:
                result["tool_calls"] = formatted_calls

        # 如果是 tool 消息，添加 tool_call_id
        if self.role == "tool" and "tool_call_id" in self.metadata:
            result["tool_call_id"] = self.metadata["tool_call_id"]

        return result

    def __str__(self) -> str:
        return f"[{self.role}] {self.content}"
