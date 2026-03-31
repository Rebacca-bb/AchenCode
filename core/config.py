"""配置管理"""

import os
from typing import Optional, Dict, Any
from pydantic import BaseModel, model_validator

from core.env import load_env

load_env()

class Config(BaseModel):
    """AchenCode配置类"""

    # LLM配置
    llm_provider: str = "zhipu"
    llm_model_id: str = "glm-4.7"
    llm_api_key: str = ""
    llm_base_url: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None

    # 系统配置
    debug: bool = False
    log_level: str = "INFO"
    show_react_steps: bool = True
    show_progress: bool = True

    # Agent配置
    max_steps: int = 50

    # 上下文工程配置（预留）
    context_window: int = 202000
    compression_threshold: float = 0.8
    min_retain_rounds: int = 10
    summary_timeout: int = 120

    # Agent Teams 配置（预留）
    enable_agent_teams: bool = False
    agent_teams_store_dir: str = ".teams"
    agent_tasks_store_dir: str = ".tasks"

    @model_validator(mode='after')
    def validate_config(self) -> 'Config':
        """验证配置"""
        if not 0 <= self.temperature <= 2:
            raise ValueError(f"temperature 必须在 0-2 之间，当前值: {self.temperature}")
        if self.max_steps < 1:
            raise ValueError(f"max_steps 必须大于 0，当前值: {self.max_steps}")
        return self

    @classmethod
    def from_env(cls) -> "Config":
        """从环境变量创建配置"""
        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "zhipu"),
            llm_model_id=os.getenv("LLM_MODEL_ID", "glm-4.7"),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_base_url=os.getenv("LLM_BASE_URL", ""),
            temperature=float(os.getenv("TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("MAX_TOKENS")) if os.getenv("MAX_TOKENS") else None,
            debug=os.getenv("DEBUG", "false").lower() == "true",
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            show_react_steps=os.getenv("SHOW_REACT_STEPS", "true").lower() == "true",
            show_progress=os.getenv("SHOW_PROGRESS", "true").lower() == "true",
            max_steps=int(os.getenv("MAX_STEPS", "50")),
            context_window=int(os.getenv("CONTEXT_WINDOW", "128000")),
            compression_threshold=float(os.getenv("COMPRESSION_THRESHOLD", "0.8")),
            min_retain_rounds=int(os.getenv("MIN_RETAIN_ROUNDS", "10")),
            summary_timeout=int(os.getenv("SUMMARY_TIMEOUT", "120")),
            enable_agent_teams=os.getenv("ENABLE_AGENT_TEAMS", "false").lower() == "true",
            agent_teams_store_dir=os.getenv("AGENT_TEAMS_STORE_DIR", ".teams"),
            agent_tasks_store_dir=os.getenv("AGENT_TASKS_STORE_DIR", ".tasks"),
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self.dict()

    def validate(self) -> bool:
        """验证配置"""
        if not self.llm_api_key:
            from .exceptions import ConfigException
            raise ConfigException("LLM_API_KEY 未配置")
        if not self.llm_base_url:
            from .exceptions import ConfigException
            raise ConfigException("LLM_BASE_URL 未配置")
        return True
