"""Config 测试"""

import pytest
import os
from core.config import Config


def test_config_defaults():
    """测试配置默认值"""
    config = Config()

    assert config.llm_provider == "zhipu"
    assert config.llm_model_id == "glm-4.7"
    assert config.temperature == 0.7
    assert config.max_steps == 50


def test_config_from_env():
    """测试从环境变量加载配置"""
    # 设置环境变量
    os.environ["LLM_PROVIDER"] = "openai"
    os.environ["LLM_MODEL_ID"] = "gpt-4"
    os.environ["LLM_API_KEY"] = "test_key_123"
    os.environ["LLM_BASE_URL"] = "https://api.test.com"
    os.environ["TEMPERATURE"] = "0.5"
    os.environ["MAX_STEPS"] = "100"

    try:
        config = Config.from_env()

        assert config.llm_provider == "openai"
        assert config.llm_model_id == "gpt-4"
        assert config.llm_api_key == "test_key_123"
        assert config.llm_base_url == "https://api.test.com"
        assert config.temperature == 0.5
        assert config.max_steps == 100
    finally:
        # 清理环境变量
        del os.environ["LLM_PROVIDER"]
        del os.environ["LLM_MODEL_ID"]
        del os.environ["LLM_API_KEY"]
        del os.environ["LLM_BASE_URL"]
        del os.environ["TEMPERATURE"]
        del os.environ["MAX_STEPS"]


def test_config_from_env_defaults():
    """测试从环境变量加载时使用默认值"""
    # 清空所有相关环境变量
    env_vars = ["LLM_PROVIDER", "LLM_MODEL_ID", "LLM_API_KEY", "LLM_BASE_URL", "TEMPERATURE", "MAX_STEPS"]
    old_values = {}

    for var in env_vars:
        if var in os.environ:
            old_values[var] = os.environ[var]
            del os.environ[var]

    try:
        config = Config.from_env()

        # 验证使用了默认值
        assert config.llm_provider == "zhipu"
        assert config.llm_model_id == "glm-4.7"
        assert config.temperature == 0.7
        assert config.max_steps == 50
    finally:
        # 恢复环境变量
        for var, value in old_values.items():
            os.environ[var] = value


def test_config_custom_values():
    """测试自定义配置值"""
    config = Config(
        llm_provider="custom",
        llm_model_id="custom-model",
        llm_api_key="custom-key",
        llm_base_url="https://custom.api.com",
        temperature=0.9,
        max_steps=200,
    )

    assert config.llm_provider == "custom"
    assert config.llm_model_id == "custom-model"
    assert config.llm_api_key == "custom-key"
    assert config.llm_base_url == "https://custom.api.com"
    assert config.temperature == 0.9
    assert config.max_steps == 200


def test_config_validation():
    """测试配置验证"""
    # 测试无效的 temperature
    with pytest.raises(Exception):
        Config(temperature=2.1)  # 超出范围

    # 测试无效的 max_steps
    with pytest.raises(Exception):
        Config(max_steps=-1)  # 负数
