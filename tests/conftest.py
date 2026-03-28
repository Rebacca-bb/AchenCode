"""Pytest 配置和共享 fixtures

提供测试所需的共享 fixtures，支持 pytest 运行。
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any


class TempProject:
    """临时测试项目"""

    def __init__(self, root: Path):
        self.root = root

    def create_file(self, path: str, content: str = ""):
        """创建文件"""
        file_path = self.root / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

    def create_dir(self, path: str):
        """创建目录"""
        dir_path = self.root / path
        dir_path.mkdir(parents=True, exist_ok=True)


def assert_same_path(path1: Path, path2: Path):
    """比较两个路径是否相同（处理 resolve() 规范化）"""
    assert path1.samefile(path2), f"路径不匹配: {path1} != {path2}"


@pytest.fixture
def temp_project():
    """
    提供临时测试项目 fixture

    Usage:
        def test_something(temp_project):
            temp_project.create_file("test.txt", "content")
            tool = ReadFileTool(project_root=temp_project.root)
            ...
    """
    temp_dir = Path(tempfile.mkdtemp())
    project = TempProject(temp_dir)

    yield project

    # 清理
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_config():
    """Mock 配置 fixture"""
    from core.config import Config
    return Config(
        llm_provider="zhipu",
        llm_model_id="glm-4.7",
        llm_api_key="test_key",
        llm_base_url="https://api.test.com",
        temperature=0.7,
        max_steps=50,
    )


@pytest.fixture
def mock_llm(mock_config):
    """Mock LLM fixture"""
    from core.llm import HelloAgentsLLM
    return HelloAgentsLLM(
        model=mock_config.llm_model_id,
        api_key=mock_config.llm_api_key,
        base_url=mock_config.llm_base_url,
        temperature=mock_config.temperature,
    )


@pytest.fixture
def tool_registry():
    """工具注册表 fixture"""
    from tools.registry import ToolRegistry
    return ToolRegistry()
