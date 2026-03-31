"""HistoryManager 测试"""

import pytest
from core.context_engine.history_manager import HistoryManager
from core.message import Message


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


def test_micro_compact_replaces_old_tool_messages():
    """micro_compact 将旧 tool 消息替换为占位符"""
    manager = HistoryManager()
    for i in range(5):
        manager.append_assistant("思考中", tool_calls=[{"id": f"call_{i}", "name": "bash"}])
        manager.append_tool(tool_call_id=f"call_{i}", content=f"输出内容_{i}", metadata={"tool_name": "bash"})

    messages = manager.to_messages(compact_tool_keep=3)

    tool_messages = [m for m in messages if m["role"] == "tool"]
    assert len(tool_messages) == 5
    assert "[Previous:" in tool_messages[0]["content"]
    assert "[Previous:" in tool_messages[1]["content"]
    assert tool_messages[2]["content"] == "输出内容_2"
    assert tool_messages[3]["content"] == "输出内容_3"
    assert tool_messages[4]["content"] == "输出内容_4"


def test_micro_compact_keeps_all_when_under_limit():
    """tool 消息数未超过保留数量时不做替换"""
    manager = HistoryManager()
    manager.append_assistant("思考中", tool_calls=[{"id": "call_1", "name": "bash"}])
    manager.append_tool(tool_call_id="call_1", content="输出", metadata={"tool_name": "bash"})

    messages = manager.to_messages(compact_tool_keep=3)

    tool_messages = [m for m in messages if m["role"] == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0]["content"] == "输出"


def test_micro_compact_default_no_compact():
    """不传 compact_tool_keep 时不做 micro-compact"""
    manager = HistoryManager()
    manager.append_assistant("思考中", tool_calls=[{"id": "call_1", "name": "bash"}])
    manager.append_tool(tool_call_id="call_1", content="原始内容", metadata={"tool_name": "bash"})

    messages = manager.to_messages()

    tool_messages = [m for m in messages if m["role"] == "tool"]
    assert tool_messages[0]["content"] == "原始内容"


def test_estimate_tokens():
    """estimate_tokens 粗略估算 token 数"""
    manager = HistoryManager()
    manager.append_user("Hello world")

    tokens = manager.estimate_tokens()
    assert tokens > 0
    assert isinstance(tokens, int)


def test_auto_compact_replaces_messages_with_summary():
    """auto_compact 将消息替换为 summary + continuation"""
    manager = HistoryManager()
    manager.append_user("帮我写一个函数")
    manager.append_assistant("好的，这是函数：")
    manager.append_tool(tool_call_id="call_1", content="写入成功", metadata={"tool_name": "write_file"})

    summary = "## 已完成工作\n- 写了一个函数"
    result = manager.auto_compact(summary=summary)

    assert result is True
    messages = manager.get_messages()
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content.startswith("[对话已压缩]")
    assert summary in messages[0].content
    assert messages[1].role == "assistant"
    assert "继续" in messages[1].content


def test_auto_compact_preserves_on_append():
    """auto_compact 后 on_append 仍然正常工作"""
    calls = []
    manager = HistoryManager(on_append=calls.append)
    manager.append_user("test")

    manager.auto_compact(summary="摘要")

    assert len(calls) >= 3


def test_rebuild_replaces_messages_without_callback():
    """rebuild 批量替换消息且不触发 on_append"""
    calls = []
    manager = HistoryManager(on_append=calls.append)
    manager.append_user("old message")

    new_msgs = [Message(content="new1", role="user"), Message(content="new2", role="assistant")]
    manager.rebuild(new_msgs)

    assert len(manager) == 2
    assert manager.get_messages()[0].content == "new1"
    assert len(calls) == 1  # only the original append, rebuild doesn't trigger


def test_set_on_append_updates_callback():
    """set_on_append 更新回调函数"""
    calls_old = []
    calls_new = []
    manager = HistoryManager(on_append=calls_old.append)

    manager.set_on_append(calls_new.append)
    manager.append_user("test")

    assert len(calls_old) == 0
    assert len(calls_new) == 1


def test_rebuild_with_empty_list():
    """rebuild 空列表清空消息"""
    manager = HistoryManager()
    manager.append_user("test")
    manager.append_assistant("response")

    manager.rebuild([])
    assert len(manager) == 0


# ── rebuild tool_call 配对修复测试 ──

def _make_msg(content, role, **metadata):
    return Message(content=content, role=role, metadata=metadata or None)


def test_rebuild_strips_orphaned_assistant_with_tool_calls():
    """rebuild 截断尾部：最后一条是 assistant(tool_calls) 但无 tool 响应"""
    msgs = [
        _make_msg("用户消息", "user"),
        _make_msg("执行中", "assistant", tool_calls=[{"id": "call_1"}]),
        _make_msg("结果", "tool", tool_call_id="call_1"),
        _make_msg("最终回答", "assistant"),
        _make_msg("新问题", "user"),
        _make_msg("执行新工具", "assistant", tool_calls=[{"id": "call_2"}]),
    ]
    manager = HistoryManager()
    manager.rebuild(msgs)
    # call_2 没有对应的 tool 响应，应被截断
    assert len(manager) == 5
    assert manager.get_messages()[-1].content == "新问题"


def test_rebuild_strips_partial_tool_responses():
    """rebuild 截断尾部：assistant 调用 2 个工具但只有 1 个响应"""
    msgs = [
        _make_msg("用户消息", "user"),
        _make_msg("执行中", "assistant", tool_calls=[{"id": "call_A"}, {"id": "call_B"}]),
        _make_msg("结果A", "tool", tool_call_id="call_A"),
        # call_B 的响应被截断
    ]
    manager = HistoryManager()
    manager.rebuild(msgs)
    # call_A 和 call_B 都不完整（call_B 缺失），截断整个 assistant + tool
    assert len(manager) == 1
    assert manager.get_messages()[0].role == "user"


def test_rebuild_preserves_complete_tool_pairs():
    """rebuild 不影响完整的 tool_call 配对"""
    msgs = [
        _make_msg("用户消息", "user"),
        _make_msg("执行中", "assistant", tool_calls=[{"id": "call_1"}]),
        _make_msg("结果", "tool", tool_call_id="call_1"),
        _make_msg("最终回答", "assistant"),
    ]
    manager = HistoryManager()
    manager.rebuild(msgs)
    assert len(manager) == 4


def test_rebuild_multiple_turns_mid_cut():
    """rebuild 多轮对话中截断中间轮次的 tool_call"""
    msgs = [
        _make_msg("问题1", "user"),
        _make_msg("执行", "assistant", tool_calls=[{"id": "c1"}]),
        _make_msg("结果1", "tool", tool_call_id="c1"),
        _make_msg("回答1", "assistant"),
        _make_msg("问题2", "user"),
        _make_msg("执行", "assistant", tool_calls=[{"id": "c2"}, {"id": "c3"}]),
        _make_msg("结果2", "tool", tool_call_id="c2"),
    ]
    manager = HistoryManager()
    manager.rebuild(msgs)
    # 第一轮完整，第二轮 call_c3 缺响应，截断不完整的 assistant+tool 序列
    # "问题2" 是合法 user 消息，保留
    assert len(manager) == 5
    assert manager.get_messages()[-1].content == "问题2"
