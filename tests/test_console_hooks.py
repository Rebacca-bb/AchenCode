"""AchenCode._console() 输出 hook 测试"""

import json
import inspect
from unittest.mock import MagicMock, patch

from agents.achen_code import AchenCode


def test_console_method_exists():
    assert hasattr(AchenCode, "_console")


def test_console_default_noop():
    """base _console 不做任何事"""
    sig = inspect.signature(AchenCode._console)
    assert "event" in sig.parameters
    agent = MagicMock(spec=AchenCode)
    agent._console({"type": "step"})
    agent._console({"type": "response", "text": "hello"})


def test_react_loop_calls_console():
    """_react_loop 调用 self._console（至少 step + response）"""
    events = []
    mock_llm = MagicMock()
    mock_llm.invoke_raw.return_value = MagicMock(
        choices=[MagicMock(message=MagicMock(content="done", tool_calls=None))]
    )
    mock_llm.provider = "test"
    mock_llm.model = "test-model"

    from core.config import Config
    config = Config(max_steps=3, temperature=0.7, context_window=128000, compression_threshold=0.8)

    with patch("core.skills.skill_loader.SkillLoader"), \
         patch("core.context_engine.summary_compressor.SummaryCompressor"):
        agent = AchenCode(name="test", llm=mock_llm, project_root="/tmp", config=config)
        agent._console = lambda e: events.append(e)
        agent.run("hello")

    types = [e["type"] for e in events]
    assert "step" in types
    assert "response" in types
    assert events[-1]["type"] == "response"


def test_react_loop_calls_console_tool_call():
    """工具调用时 _console 收到 tool 事件"""
    events = []
    mock_tool_call = MagicMock()
    mock_tool_call.id = "c1"
    mock_tool_call.function.name = "bash"
    mock_tool_call.function.arguments = json.dumps({"command": "ls"})

    responses = [
        MagicMock(choices=[MagicMock(message=MagicMock(content="", tool_calls=[mock_tool_call]))]),
        MagicMock(choices=[MagicMock(message=MagicMock(content="ok", tool_calls=None))]),
    ]
    mock_llm = MagicMock()
    mock_llm.invoke_raw.side_effect = responses
    mock_llm.provider = "test"
    mock_llm.model = "test"

    from core.config import Config
    config = Config(max_steps=10, temperature=0.7, context_window=128000, compression_threshold=0.8)

    with patch("core.skills.skill_loader.SkillLoader"), \
         patch("core.context_engine.summary_compressor.SummaryCompressor"):
        agent = AchenCode(name="test", llm=mock_llm, project_root="/tmp", config=config)
        agent._console = lambda e: events.append(e)
        agent.run("hello")

    tool_events = [e for e in events if e["type"] == "tool"]
    assert len(tool_events) == 1
    assert tool_events[0]["name"] == "bash"
