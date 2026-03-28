"""Message 类测试"""

import pytest
from core.message import Message
from datetime import datetime


def test_create_user_message():
    """测试创建用户消息"""
    msg = Message(content="Hello", role="user")
    assert msg.content == "Hello"
    assert msg.role == "user"
    assert msg.metadata is None


def test_create_assistant_message():
    """测试创建助手消息"""
    msg = Message(content="Hi there", role="assistant")
    assert msg.content == "Hi there"
    assert msg.role == "assistant"


def test_create_tool_message():
    """测试创建工具消息"""
    msg = Message(content="Result", role="tool")
    assert msg.content == "Result"
    assert msg.role == "tool"


def test_create_message_with_metadata():
    """测试创建带元数据的消息"""
    metadata = {"tool_calls": [{"id": "123", "name": "bash"}]}
    msg = Message(content="Tool call", role="assistant", metadata=metadata)
    assert msg.metadata == metadata


def test_message_to_dict_basic():
    """测试消息转换为字典（基础）"""
    msg = Message(content="Test", role="user")
    msg_dict = msg.to_dict()
    assert msg_dict["role"] == "user"
    assert msg_dict["content"] == "Test"


def test_message_to_dict_with_tool_calls():
    """测试消息转换为字典（带 tool_calls）"""
    tool_calls = [
        {
            "id": "call_123",
            "type": "function",
            "function": {
                "name": "bash",
                "arguments": '{"command": "ls"}'
            }
        }
    ]
    msg = Message(
        content="Executing bash",
        role="assistant",
        metadata={"tool_calls": tool_calls}
    )
    msg_dict = msg.to_dict()

    assert msg_dict["role"] == "assistant"
    assert "tool_calls" in msg_dict
    assert len(msg_dict["tool_calls"]) == 1
    assert msg_dict["tool_calls"][0]["id"] == "call_123"


def test_message_to_dict_with_tool_call_id():
    """测试工具消息转换（带 tool_call_id）"""
    msg = Message(
        content="Success",
        role="tool",
        metadata={"tool_call_id": "call_123", "tool_name": "bash"}
    )
    msg_dict = msg.to_dict()

    assert msg_dict["role"] == "tool"
    assert msg_dict["tool_call_id"] == "call_123"


def test_message_timestamp():
    """测试消息时间戳"""
    before = datetime.now()
    msg = Message(content="Test", role="user")
    after = datetime.now()

    assert msg.timestamp is not None
    assert before <= msg.timestamp <= after


def test_message_default_timestamp():
    """测试消息默认时间戳"""
    msg = Message(content="Test", role="user")
    assert isinstance(msg.timestamp, datetime)
