"""历史记录管理器

负责管理对话历史，支持：
- 消息追加（user/assistant/tool）
- 历史转换为 LLM messages 格式
- micro-compact：压缩旧 tool 消息为占位符
- auto-compact：用摘要替换全部消息
"""

from typing import List, Dict, Any, Optional, Callable
from core.message import Message


class HistoryManager:
    """
    历史记录管理器

    职责：
    1. 管理会话历史消息
    2. 提供添加/获取消息的接口
    3. 转换为 LLM messages 格式
    4. micro-compact：压缩旧 tool 消息为占位符（非破坏性）
    5. auto-compact：用摘要替换全部消息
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

    def to_messages(self, compact_tool_keep: int = 0) -> List[Dict[str, Any]]:
        """
        转换为 LLM messages 格式

        Args:
            compact_tool_keep: micro-compact 保留最近 N 个 tool 消息的完整内容，
                              0 表示不压缩（返回原始消息的副本）

        Returns:
            LLM API 可用的 messages 列表
        """
        if compact_tool_keep <= 0:
            return [msg.to_dict() for msg in self._messages]

        # 收集所有 tool 消息的索引
        tool_indices = [i for i, msg in enumerate(self._messages) if msg.role == "tool"]
        if len(tool_indices) <= compact_tool_keep:
            return [msg.to_dict() for msg in self._messages]

        # 需要被压缩的 tool 消息索引（保留最近 N 个）
        to_clear = set(tool_indices[:-compact_tool_keep])

        messages = []
        for i, msg in enumerate(self._messages):
            d = msg.to_dict()
            if i in to_clear and msg.role == "tool":
                tool_name = (msg.metadata or {}).get("tool_name", "unknown")
                d["content"] = f"[Previous: used {tool_name}]"
            messages.append(d)

        return messages

    def estimate_tokens(self, pending_input: str = "") -> int:
        """粗略估算当前历史 + 待输入的 token 数（~4 字符/token）"""
        all_text = pending_input
        for msg in self._messages:
            all_text += msg.content
        return len(all_text) // 4

    def auto_compact(self, summary: str) -> bool:
        """
        执行 auto-compact：用 summary 替换所有消息

        Args:
            summary: 摘要文本

        Returns:
            True 表示压缩成功
        """
        if not summary:
            return False

        summary_msg = Message(
            content=f"[对话已压缩]\n\n{summary}",
            role="user",
        )
        continuation_msg = Message(
            content="好的，我已了解上下文摘要，将继续工作。",
            role="assistant",
        )

        self._messages.clear()
        self._messages.append(summary_msg)
        if self._on_append:
            self._on_append(summary_msg)
        self._messages.append(continuation_msg)
        if self._on_append:
            self._on_append(continuation_msg)

        return True

    def get_messages(self) -> List[Message]:
        """获取原始消息列表"""
        return list(self._messages)

    def clear(self):
        """清空历史记录"""
        self._messages.clear()

    def rebuild(self, messages: List[Message]) -> None:
        """
        批量替换消息（不触发 on_append），并修复 tool_call 配对。

        如果截断点落在 assistant(tool_calls) 和对应 tool 响应之间，
        会自动移除不完整的尾部序列，确保 LLM API 不会报错。

        Args:
            messages: 新的消息列表
        """
        self._messages = list(messages)
        self._ensure_tool_pairing()

    def _ensure_tool_pairing(self) -> None:
        """确保 tool_call / tool 响应配对完整，截断不完整的尾部序列。

        LLM API 要求每个 assistant(tool_calls) 之后必须紧跟对应数量
        的 tool 响应消息，否则返回 400 错误。此方法从前往后扫描，
        遇到配对不完整时截断。
        """
        i = 0
        while i < len(self._messages):
            msg = self._messages[i]
            if msg.role != "assistant":
                i += 1
                continue

            tool_calls = (msg.metadata or {}).get("tool_calls")
            if not tool_calls:
                i += 1
                continue

            # 收集此 assistant 消息的 tool_call_ids
            call_ids: set[str] = set()
            for tc in tool_calls:
                if isinstance(tc, dict):
                    cid = tc.get("id")
                elif hasattr(tc, "id"):
                    cid = tc.id
                else:
                    continue
                if cid:
                    call_ids.add(cid)

            if not call_ids:
                i += 1
                continue

            # 向后查找连续的 tool 响应
            j = i + 1
            response_ids: set[str] = set()
            while j < len(self._messages) and self._messages[j].role == "tool":
                tcid = (self._messages[j].metadata or {}).get("tool_call_id", "")
                if tcid:
                    response_ids.add(tcid)
                j += 1

            if not call_ids.issubset(response_ids):
                # 配对不完整，截断从此 assistant 开始的全部消息
                self._messages = self._messages[:i]
                break

            i = j  # 跳过已验证的 tool 响应

    def set_on_append(self, callback: Optional[Callable[[Message], None]]) -> None:
        """
        更新 on_append 回调

        Args:
            callback: 新的回调函数，None 表示取消回调
        """
        self._on_append = callback

    def __len__(self) -> int:
        """获取消息数量"""
        return len(self._messages)
