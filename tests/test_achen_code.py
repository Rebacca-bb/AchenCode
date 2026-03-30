"""AchenCode agent 测试"""

import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path
from agents.achen_code import AchenCode
from core.config import Config


@pytest.fixture
def mock_llm():
    llm = MagicMock()
    llm.provider = "test"
    llm.model = "test-model"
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


class TestAchenCodeManualCompact:
    def test_manual_compact_returns_true_on_success(self, mock_llm, config, tmp_path):
        with patch("agents.achen_code.SkillLoader"), \
             patch("agents.achen_code.ContextBuilder"):
            agent = AchenCode(
                name="test", llm=mock_llm,
                project_root=tmp_path, config=config,
            )
            agent.summary_compressor.compress = MagicMock(return_value="## 摘要")
            agent.history_manager.append_user("test")
            agent.history_manager.append_assistant("response")

            result = agent.manual_compact()

            assert result is True
            assert len(agent.history_manager) == 2
            assert "对话已压缩" in agent.history_manager.get_messages()[0].content

    def test_manual_compact_returns_false_on_failure(self, mock_llm, config, tmp_path):
        with patch("agents.achen_code.SkillLoader"), \
             patch("agents.achen_code.ContextBuilder"):
            agent = AchenCode(
                name="test", llm=mock_llm,
                project_root=tmp_path, config=config,
            )
            agent.summary_compressor.compress = MagicMock(return_value=None)

            result = agent.manual_compact()

            assert result is False
