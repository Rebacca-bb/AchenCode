"""ContextBuilder 测试"""

import shutil
import tempfile
import time
from pathlib import Path

import pytest
from core.context_engine.context_builder import ContextBuilder


class DummyToolRegistry:
    """模拟工具注册表"""

    def get_openai_tools(self):
        return [
            {
                "type": "function",
                "function": {
                    "name": "bash",
                    "description": "执行 shell 命令"
                }
            }
        ]


def test_context_builder_init(temp_project):
    """测试 ContextBuilder 初始化"""
    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )
    assert builder.tool_registry is not None
    assert builder.project_root == temp_project.root


def test_build_messages_with_history(temp_project):
    """测试构建带历史的消息列表"""
    # 创建系统提示词文件
    temp_project.create_file(
        "prompts/agents_prompts/achencode_system_prompt.py",
        "system_prompt = '你是 AchenCode\\n{tools}\\n请使用工具完成任务。'"
    )

    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    history = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi"},
    ]

    messages = builder.build_messages(history)

    # 验证消息结构
    assert len(messages) == 3
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert messages[2]["role"] == "assistant"


def test_system_prompt_override(temp_project):
    """测试系统提示词覆盖"""
    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
        system_prompt_override="自定义提示词 {tools}",
    )

    messages = builder.build_messages([])
    assert len(messages) == 1
    assert "自定义提示词" in messages[0]["content"]


def test_load_system_prompt_from_file(temp_project):
    """测试从文件加载系统提示词"""
    temp_project.create_file(
        "prompts/agents_prompts/achencode_system_prompt.py",
        "system_prompt = '测试提示词 {tools}'"
    )

    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    prompt = builder._load_system_prompt()
    assert "测试提示词" in prompt
    assert "{tools}" in prompt


def test_load_system_prompt_file_not_found(temp_project):
    """测试文件不存在时返回空字符串"""
    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    prompt = builder._load_system_prompt()
    assert prompt == ""


def test_build_tools_description(temp_project):
    """测试构建工具描述"""
    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    description = builder._build_tools_description()
    assert "**可用工具**：" in description
    assert "bash" in description


def test_load_tool_prompts(temp_project):
    """测试加载工具 prompts"""
    temp_project.create_file(
        "prompts/tools_prompts/bash_prompt.py",
        'bash_prompt = "**Bash Tool**\\n\\n执行命令"'
    )

    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    tool_prompts = builder._load_tool_prompts()
    assert "**Bash Tool**" in tool_prompts
    assert "执行命令" in tool_prompts


def test_load_tool_prompts_no_directory(temp_project):
    """测试 tools_prompts 目录不存在"""
    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    tool_prompts = builder._load_tool_prompts()
    assert tool_prompts == ""


def test_build_system_message_with_tools(temp_project):
    """测试构建系统消息（包含工具）"""
    temp_project.create_file(
        "prompts/agents_prompts/achencode_system_prompt.py",
        "system_prompt = 'Agent\\n{tools}'"
    )

    builder = ContextBuilder(
        tool_registry=DummyToolRegistry(),
        project_root=str(temp_project.root),
    )

    system_msg = builder._build_system_message()
    assert system_msg is not None
    assert system_msg["role"] == "system"
    assert "Agent" in system_msg["content"]
    assert "bash" in system_msg["content"]


# ============================================================
# L2 CODE_LAW 测试
# ============================================================


@pytest.fixture
def project_with_code_law():
    """带 CODE_LAW.md 的临时项目"""
    tmp = Path(tempfile.mkdtemp())
    code_law = tmp / "CODE_LAW.md"
    code_law.write_text("# 项目规则\n\n这是一个测试项目。", encoding="utf-8")
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def project_without_code_law():
    """没有 CODE_LAW.md 的临时项目"""
    tmp = Path(tempfile.mkdtemp())
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def builder_with_code_law(project_with_code_law):
    """提供带 CODE_LAW.md 的 ContextBuilder 实例"""
    return ContextBuilder(
        tool_registry=None,
        project_root=str(project_with_code_law),
    )


class TestLoadCodeLaw:
    """_load_code_law() 测试"""

    def test_returns_content_when_file_exists(self, builder_with_code_law):
        result = builder_with_code_law._load_code_law()
        assert "# 项目规则" in result
        assert "这是一个测试项目" in result

    def test_returns_empty_when_file_missing(self, project_without_code_law):
        b = ContextBuilder(
            tool_registry=None,
            project_root=str(project_without_code_law),
        )
        result = b._load_code_law()
        assert result == ""

    def test_mtime_cache_returns_same_content(self, builder_with_code_law):
        first = builder_with_code_law._load_code_law()
        second = builder_with_code_law._load_code_law()
        assert first == second
        assert builder_with_code_law._cached_code_law_mtime > 0

    def test_mtime_cache_invalidates_on_change(self, builder_with_code_law, project_with_code_law):
        first = builder_with_code_law._load_code_law()
        code_law = project_with_code_law / "CODE_LAW.md"
        time.sleep(0.01)
        code_law.write_text("# 新规则\n\n已更新。", encoding="utf-8")
        second = builder_with_code_law._load_code_law()
        assert second != first
        assert "新规则" in second


class TestBuildMessagesL2:
    """build_messages() L2 层注入测试"""

    def test_l2_injected_when_code_law_exists(self, builder_with_code_law):
        messages = builder_with_code_law.build_messages([])
        system_msgs = [m for m in messages if m.get("role") == "system"]
        code_law_msgs = [m for m in system_msgs if "CODE_LAW" in m.get("content", "")]
        assert len(code_law_msgs) == 1

    def test_no_l2_when_code_law_missing(self, project_without_code_law):
        b = ContextBuilder(
            tool_registry=None,
            project_root=str(project_without_code_law),
        )
        messages = b.build_messages([])
        system_msgs = [m for m in messages if m.get("role") == "system"]
        code_law_msgs = [m for m in system_msgs if "CODE_LAW" in m.get("content", "")]
        assert len(code_law_msgs) == 0

    def test_l2_between_l1_and_history(self, builder_with_code_law):
        history = [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]
        messages = builder_with_code_law.build_messages(history)
        last_system_idx = max(
            i for i, m in enumerate(messages) if m.get("role") == "system"
        )
        first_user_idx = next(
            i for i, m in enumerate(messages) if m.get("role") == "user"
        )
        assert last_system_idx < first_user_idx
