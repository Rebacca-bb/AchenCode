"""ContextBuilder 测试"""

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
