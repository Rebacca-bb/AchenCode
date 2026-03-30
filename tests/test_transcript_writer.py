"""TranscriptWriter 测试"""

import json
import pytest
from pathlib import Path
from core.message import Message
from session.transcript import TranscriptWriter


@pytest.fixture
def transcript_dir(tmp_path):
    """临时 transcript 目录"""
    return tmp_path / "sessions"


@pytest.fixture
def writer(transcript_dir):
    """创建 TranscriptWriter"""
    path = transcript_dir / "test_session" / "messages.jsonl"
    return TranscriptWriter(file_path=path)


class TestTranscriptWriter:
    def test_creates_directory_on_init(self, transcript_dir):
        """初始化时自动创建目录"""
        path = transcript_dir / "new_session" / "messages.jsonl"
        TranscriptWriter(file_path=path)

        assert path.parent.exists()

    def test_append_single_message(self, writer):
        """追加单条消息"""
        msg = Message(content="你好", role="user")
        writer.append(msg)

        lines = writer.file_path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 1

        data = json.loads(lines[0])
        assert data["role"] == "user"
        assert data["content"] == "你好"
        assert "timestamp" in data

    def test_append_multiple_messages(self, writer):
        """追加多条消息"""
        writer.append(Message(content="问题", role="user"))
        writer.append(Message(content="回答", role="assistant"))

        lines = writer.file_path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 2

    def test_append_tool_message_with_metadata(self, writer):
        """追加带 metadata 的 tool 消息"""
        msg = Message(
            content='{"status": "success"}',
            role="tool",
            metadata={"tool_call_id": "call_abc", "tool_name": "bash"}
        )
        writer.append(msg)

        data = json.loads(writer.file_path.read_text(encoding="utf-8").strip())
        assert data["role"] == "tool"
        assert data["tool_call_id"] == "call_abc"
        assert "timestamp" in data

    def test_append_chinese_content(self, writer):
        """追加中文内容"""
        msg = Message(content="这是一段中文测试内容", role="user")
        writer.append(msg)

        data = json.loads(writer.file_path.read_text(encoding="utf-8").strip())
        assert data["content"] == "这是一段中文测试内容"

    def test_append_preserves_tool_calls(self, writer):
        """追加带 tool_calls 的 assistant 消息"""
        tool_calls = [{"id": "call_1", "type": "function", "function": {"name": "bash", "arguments": "{}"}}]
        msg = Message(
            content="执行中",
            role="assistant",
            metadata={"tool_calls": tool_calls}
        )
        writer.append(msg)

        data = json.loads(writer.file_path.read_text(encoding="utf-8").strip())
        assert "tool_calls" in data
        assert len(data["tool_calls"]) == 1
