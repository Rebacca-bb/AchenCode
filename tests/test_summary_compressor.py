"""SummaryCompressor 测试"""

import pytest
from unittest.mock import MagicMock, patch
from core.context_engine.summary_compressor import SummaryCompressor
from core.config import Config


@pytest.fixture
def mock_llm():
    """Mock LLM"""
    llm = MagicMock()
    llm.invoke.return_value = "## 已完成工作\n- 创建了文件\n\n## 文件变更\n- `test.py`: 新建"
    return llm


@pytest.fixture
def config():
    return Config(
        llm_provider="test",
        llm_model_id="test",
        llm_api_key="test",
        llm_base_url="http://test",
        summary_timeout=10,
    )


class TestSummaryCompressor:
    def test_compress_returns_summary_string(self, mock_llm, config):
        """compress 返回摘要字符串"""
        compressor = SummaryCompressor(llm=mock_llm, config=config)
        messages = [
            {"role": "user", "content": "帮我创建一个文件"},
            {"role": "assistant", "content": "好的，已创建。"},
        ]

        result = compressor.compress(messages)

        assert isinstance(result, str)
        assert "已完成工作" in result

    def test_compress_calls_llm_with_messages(self, mock_llm, config):
        """compress 调用 LLM 并传入消息"""
        compressor = SummaryCompressor(llm=mock_llm, config=config)
        messages = [{"role": "user", "content": "test"}]

        compressor.compress(messages)

        mock_llm.invoke.assert_called_once()
        call_args = mock_llm.invoke.call_args
        assert call_args[0][0][0]["role"] == "user"

    def test_compress_with_empty_messages(self, mock_llm, config):
        """空消息列表返回 None"""
        compressor = SummaryCompressor(llm=mock_llm, config=config)

        result = compressor.compress([])

        assert result is None

    def test_compress_with_none_summary_response(self, config):
        """LLM 返回 None 时 compress 返回 None"""
        llm = MagicMock()
        llm.invoke.return_value = None

        compressor = SummaryCompressor(llm=llm, config=config)
        result = compressor.compress([{"role": "user", "content": "test"}])

        # invoke returns None, which is falsy, so compress should handle it
        assert result is None
