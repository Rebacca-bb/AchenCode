"""HistoryManager 测试"""

import pytest
from core.context_engine.history_manager import HistoryManager


def test_history_manager_init():
    """测试历史管理器初始化"""
    manager = HistoryManager()
    assert len(manager) == 0


def test_append_user_message():
    """测试添加用户消息"""
    manager = HistoryManager()
    msg = manager.append_user("Hello")

    assert msg.content == "Hello"
    assert msg.role == "user"
    assert len(manager) == 1


def test_append_assistant_message():
    """测试添加助手消息"""
    manager = HistoryManager()
    msg = manager.append_assistant("Hi there")

    assert msg.content == "Hi there"
    assert msg.role == "assistant"
    assert len(manager) == 1


def test_append_assistant_message_with_tool_calls():
    """测试添加带工具调用的助手消息"""
    tool_calls = [
        {"id": "call_123", "name": "bash"}
    ]

    manager = HistoryManager()
    msg = manager.append_assistant(
        content="Executing",
        tool_calls=tool_calls
    )

    assert msg.role == "assistant"
    assert msg.metadata["tool_calls"] == tool_calls


def test_append_tool_message():
    """测试添加工具消息"""
    manager = HistoryManager()
    msg = manager.append_tool(
        tool_call_id="call_123",
        content="Success"
    )

    assert msg.content == "Success"
    assert msg.role == "tool"
    assert msg.metadata["tool_call_id"] == "call_123"


def test_to_messages():
    """测试转换为 LLM messages 格式"""
    manager = HistoryManager()
    manager.append_user("Hello")
    manager.append_assistant("Hi")

    messages = manager.to_messages()

    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "Hi"


def test_to_messages_with_tool_calls():
    """测试转换带工具调用的消息"""
    manager = HistoryManager()

    tool_calls = [{"id": "call_123", "type": "function", "function": {"name": "bash", "arguments": "{}"}}]
    manager.append_assistant("Executing", tool_calls=tool_calls)
    manager.append_tool("call_123", "Done")

    messages = manager.to_messages()

    assert len(messages) == 2
    assert messages[0]["role"] == "assistant"
    assert "tool_calls" in messages[0]
    assert messages[1]["role"] == "tool"
    assert messages[1]["tool_call_id"] == "call_123"


def test_get_messages():
    """测试获取消息列表"""
    manager = HistoryManager()
    msg1 = manager.append_user("Hello")
    msg2 = manager.append_assistant("Hi")

    messages = manager.get_messages()

    assert len(messages) == 2
    assert messages[0] == msg1
    assert messages[1] == msg2


def test_clear_history():
    """测试清空历史"""
    manager = HistoryManager()
    manager.append_user("Hello")
    manager.append_assistant("Hi")

    assert len(manager) == 2

    manager.clear()

    assert len(manager) == 0


def test_history_length():
    """测试历史长度"""
    manager = HistoryManager()
    assert len(manager) == 0

    manager.append_user("Hello")
    assert len(manager) == 1

    manager.append_assistant("Hi")
    assert len(manager) == 2


def test_multiple_conversation_turns():
    """测试多轮对话"""
    manager = HistoryManager()

    manager.append_user("First")
    manager.append_assistant("Response 1")
    manager.append_user("Second")
    manager.append_assistant("Response 2")

    messages = manager.to_messages()

    assert len(messages) == 4
    assert messages[0]["content"] == "First"
    assert messages[2]["content"] == "Second"


def test_on_append_called_on_user_message():
    """on_append 在 append_user 时被调用"""
    calls = []

    def callback(msg):
        calls.append(msg)

    manager = HistoryManager(on_append=callback)
    msg = manager.append_user("Hello")

    assert len(calls) == 1
    assert calls[0].content == "Hello"
    assert calls[0].role == "user"


def test_on_append_called_on_assistant_message():
    """on_append 在 append_assistant 时被调用"""
    calls = []

    manager = HistoryManager(on_append=calls.append)
    manager.append_assistant("Hi", tool_calls=[{"id": "call_1"}])

    assert len(calls) == 1
    assert calls[0].role == "assistant"


def test_on_append_called_on_tool_message():
    """on_append 在 append_tool 时被调用"""
    calls = []

    manager = HistoryManager(on_append=calls.append)
    manager.append_tool(tool_call_id="call_1", content="Done")

    assert len(calls) == 1
    assert calls[0].role == "tool"


def test_on_append_none_does_not_break():
    """on_append=None 时不影响现有行为"""
    manager = HistoryManager()
    msg = manager.append_user("Hello")

    assert msg.content == "Hello"
    assert len(manager) == 1


def test_existing_tests_still_pass_without_on_append():
    """不传 on_append 时现有测试不受影响"""
    manager = HistoryManager()
    manager.append_user("Hello")
    manager.append_assistant("Hi")

    assert len(manager) == 2
    assert manager.to_messages()[0]["content"] == "Hello"
