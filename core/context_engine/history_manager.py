"""历史记录管理器 - 简化版

负责管理对话历史，支持：
- 消息追加（user/assistant/tool）
- 历史转换为 LLM messages 格式
- 未来：压缩、总结等高级功能
"""

from typing import List, Dict, Any, Optional, Callable
from core.message import Message


class HistoryManager:
    """
    历史记录管理器（简化版）

    职责：
    1. 管理会话历史消息
    2. 提供添加/获取消息的接口
    3. 转换为 LLM messages 格式
    4. 未来：压缩、总结
    """

    def __init__(self, on_append: Optional[Callable[[Message], None]] = None):
        """初始化历史管理器"""
        self._messages: List[Message] = []
        self._on_append = on_append

    def append_user(self, content: str, metadata: Optional[Dict] = None) -> Message:
        """
        添加用户消息

        Args:
            content: 用户输入内容
            metadata: 可选的元数据

        Returns:
            创建的 Message 对象
        """
        msg = Message(content=content, role="user", metadata=metadata)
        self._messages.append(msg)
        if self._on_append:
            self._on_append(msg)
        return msg

    def append_assistant(
        self,
        content: str,
        tool_calls: Optional[List[Dict]] = None,
        metadata: Optional[Dict] = None,
    ) -> Message:
        """
        添加助手消息

        Args:
            content: 助手回复内容
            tool_calls: 可选的工具调用列表
            metadata: 可选的元数据

        Returns:
            创建的 Message 对象
        """
        msg_metadata = metadata or {}
        if tool_calls:
            msg_metadata["tool_calls"] = tool_calls

        msg = Message(content=content, role="assistant", metadata=msg_metadata)
        self._messages.append(msg)
        if self._on_append:
            self._on_append(msg)
        return msg

    def append_tool(
        self,
        tool_call_id: str,
        content: str,
        metadata: Optional[Dict] = None,
    ) -> Message:
        """
        添加工具返回消息

        Args:
            tool_call_id: 工具调用 ID
            content: 工具返回内容
            metadata: 可选的元数据

        Returns:
            创建的 Message 对象
        """
        msg_metadata = metadata or {}
        msg_metadata["tool_call_id"] = tool_call_id

        msg = Message(content=content, role="tool", metadata=msg_metadata)
        self._messages.append(msg)
        if self._on_append:
            self._on_append(msg)
        return msg

    def to_messages(self) -> List[Dict[str, Any]]:
        """
        转换为 LLM messages 格式

        Returns:
            LLM API 可用的 messages 列表
        """
        return [msg.to_dict() for msg in self._messages]

    def get_messages(self) -> List[Message]:
        """获取原始消息列表"""
        return list(self._messages)

    def clear(self):
        """清空历史记录"""
        self._messages.clear()

    def __len__(self) -> int:
        """获取消息数量"""
        return len(self._messages)
