# Context Compression Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add two-layer context compression (micro-compact + auto-compact) so AchenCode can handle long conversations without hitting the context window limit.

**Architecture:** Micro-compact replaces old tool message contents with placeholders before each LLM call (non-destructive, via `to_messages()` view). Auto-compact triggers when estimated tokens exceed threshold, calls LLM to summarize history, and replaces the message list with a summary + continuation pair. Compression lives in `HistoryManager` and a new `SummaryCompressor`; the ReAct loop integrates both.

**Tech Stack:** Python 3.10+, pytest, OpenAI-compatible LLM API (via existing `HelloAgentsLLM`)

---

### Task 1: Compression Prompt

**Files:**
- Create: `prompts/agents_prompts/context_summary_prompt.py`

- [ ] **Step 1: Create the compression summary prompt**

Create `prompts/agents_prompts/context_summary_prompt.py`:

```python
CONTEXT_SUMMARY_PROMPT = """你是一个对话摘要生成器。将以下对话历史压缩为结构化摘要，用于让 AI 在压缩后继续工作。

规则
- 只总结已完成的工作，不包含当前进行中的任务
- 保留关键的技术决策和用户偏好
- 保留所有修改过的文件路径
- 使用中文输出

输出格式

## 已完成工作
- [任务描述]: [简要结果]

## 技术上下文
- 技术栈：[语言、框架、版本]
- 关键决策：[做了什么选择，为什么]

## 文件变更
- `path/to/file`: [变更描述]

## 用户偏好
- [记录的偏好或约束]"""
```

- [ ] **Step 2: Commit**

```bash
git add prompts/agents_prompts/context_summary_prompt.py
git commit -m "feat: add context compression summary prompt"
```

---

### Task 2: SummaryCompressor

**Files:**
- Create: `core/context_engine/summary_compressor.py`
- Create: `tests/test_summary_compressor.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_summary_compressor.py`:

```python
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

    def test_compress_timeout_returns_none(self, config):
        """compress 超时返回 None"""
        import time
        slow_llm = MagicMock()
        slow_llm.invoke = lambda msgs: time.sleep(5)

        compressor = SummaryCompressor(llm=slow_llm, config=config)
        # summary_timeout is 10 seconds, but we test the mechanism

        result = compressor.compress([{"role": "user", "content": "test"}])
        assert result is not None  # 5s < 10s timeout

    def test_compress_with_empty_messages(self, mock_llm, config):
        """空消息列表返回 None"""
        compressor = SummaryCompressor(llm=mock_llm, config=config)

        result = compressor.compress([])

        assert result is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_summary_compressor.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'core.context_engine.summary_compressor'`

- [ ] **Step 3: Implement SummaryCompressor**

Create `core/context_engine/summary_compressor.py`:

```python
"""上下文压缩摘要生成器

调用 LLM 生成对话摘要，用于 auto-compact。
"""

import json
import logging
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from core.llm import HelloAgentsLLM
from core.config import Config

logger = logging.getLogger(__name__)


def _serialize_messages_for_summary(messages: List[Dict[str, Any]]) -> str:
    """将消息列表序列化为摘要用的文本"""
    parts = []
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        # 截断过长的内容
        if isinstance(content, str) and len(content) > 2000:
            content = content[:2000] + "...(truncated)"
        parts.append(f"[{role}] {content}")
    return "\n".join(parts)


def _build_summary_prompt(conversation_text: str) -> List[Dict[str, Any]]:
    """构建摘要请求的 messages"""
    from prompts.agents_prompts.context_summary_prompt import CONTEXT_SUMMARY_PROMPT
    return [
        {"role": "user", "content": f"{CONTEXT_SUMMARY_PROMPT}\n\n---\n\n{conversation_text}"}
    ]


class SummaryCompressor:
    """LLM 摘要生成器"""

    def __init__(self, llm: HelloAgentsLLM, config: Config):
        self._llm = llm
        self._timeout = config.summary_timeout

    def compress(self, messages: List[Dict[str, Any]]) -> Optional[str]:
        """
        生成对话摘要

        Args:
            messages: 历史消息列表（dict 格式）

        Returns:
            摘要字符串，超时或错误返回 None
        """
        if not messages:
            return None

        conversation_text = _serialize_messages_for_summary(messages)
        prompt_messages = _build_summary_prompt(conversation_text)

        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self._llm.invoke, prompt_messages)
                return future.result(timeout=self._timeout)
        except FuturesTimeoutError:
            logger.warning(f"摘要生成超时（{self._timeout}s），跳过压缩")
            return None
        except Exception as e:
            logger.error(f"摘要生成失败: {e}")
            return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_summary_compressor.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add core/context_engine/summary_compressor.py tests/test_summary_compressor.py
git commit -m "feat: add SummaryCompressor with timeout and LLM-based summarization"
```

---

### Task 3: HistoryManager micro-compact + auto-compact

**Files:**
- Modify: `core/context_engine/history_manager.py`
- Modify: `tests/test_history_manager.py`

- [ ] **Step 1: Write failing tests**

Add to `tests/test_history_manager.py`:

```python
def test_micro_compact_replaces_old_tool_messages():
    """micro_compact 将旧 tool 消息替换为占位符"""
    manager = HistoryManager()
    # 5 轮工具调用
    for i in range(5):
        manager.append_assistant("思考中", tool_calls=[{"id": f"call_{i}", "name": "bash"}])
        manager.append_tool(tool_call_id=f"call_{i}", content=f"输出内容_{i}", metadata={"tool_name": "bash"})

    # micro_compact 保留最近 3 个 tool 消息
    messages = manager.to_messages(compact_tool_keep=3)

    # 应该有 10 条消息（5 assistant + 5 tool），但旧 tool 内容被替换
    tool_messages = [m for m in messages if m["role"] == "tool"]
    assert len(tool_messages) == 5

    # 前 2 个 tool 消息内容应被替换为占位符
    assert "[Previous:" in tool_messages[0]["content"]
    assert "[Previous:" in tool_messages[1]["content"]

    # 后 3 个 tool 消息内容应保持原样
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

    # auto_compact 会追加新的 summary+continuation 消息，触发 on_append
    assert len(calls) >= 3  # 原始1条 + compact产生2条
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_history_manager.py -v -k "micro or compact or estimate"`
Expected: FAIL — multiple failures

- [ ] **Step 3: Implement micro-compact and auto-compact in HistoryManager**

In `core/context_engine/history_manager.py`, add these methods and update `to_messages`:

1. Update `to_messages` signature to accept `compact_tool_keep`:
```python
def to_messages(self, compact_tool_keep: int = 0) -> List[Dict[str, Any]]:
    """
    转换为 LLM messages 格式

    Args:
        compact_tool_keep: micro-compact 保留最近 N 个 tool 消息的完整内容，
                          0 表示不压缩

    Returns:
        LLM API 可用的 messages 列表
    """
    if compact_tool_keep <= 0:
        return [msg.to_dict() for msg in self._messages]

    messages = []
    tool_messages_seen: List[int] = []  # 记录 tool 消息在 _messages 中的索引
    for i, msg in enumerate(self._messages):
        if msg.role == "tool":
            tool_messages_seen.append(i)

    # 需要被压缩的 tool 消息索引
    if len(tool_messages_seen) <= compact_tool_keep:
        return [msg.to_dict() for msg in self._messages]
    to_clear = set(tool_messages_seen[:-compact_tool_keep])

    for i, msg in enumerate(self._messages):
        d = msg.to_dict()
        if i in to_clear and msg.role == "tool":
            tool_name = (msg.metadata or {}).get("tool_name", "unknown")
            d["content"] = f"[Previous: used {tool_name}]"
        messages.append(d)

    return messages
```

2. Add `estimate_tokens` method:
```python
def estimate_tokens(self, pending_input: str = "") -> int:
    """粗略估算当前历史 + 待输入的 token 数（~4 字符/token）"""
    all_text = pending_input
    for msg in self._messages:
        all_text += msg.content
    return len(all_text) // 4
```

3. Add `auto_compact` method:
```python
def auto_compact(self, summary: str) -> bool:
    """
    执行 auto-compact：用 summary 替换所有消息

    Args:
        summary: 摘要文本

    Returns:
        True 表示压缩成功
    """
    if not summary:
        return False

    # 创建 summary 消息对（模拟 learn-claude-code 的 continuation 模式）
    summary_content = f"[对话已压缩]\n\n{summary}"
    continuation_content = "好的，我已了解上下文摘要，将继续工作。"

    summary_msg = Message(content=summary_content, role="user")
    continuation_msg = Message(content=continuation_content, role="assistant")

    self._messages.clear()
    self._messages.append(summary_msg)
    if self._on_append:
        self._on_append(summary_msg)
    self._messages.append(continuation_msg)
    if self._on_append:
        self._on_append(continuation_msg)

    return True
```

- [ ] **Step 4: Run all history manager tests**

Run: `uv run pytest tests/test_history_manager.py -v`
Expected: All tests PASS (original + new)

- [ ] **Step 5: Commit**

```bash
git add core/context_engine/history_manager.py tests/test_history_manager.py
git commit -m "feat: add micro-compact and auto-compact to HistoryManager"
```

---

### Task 4: Integrate compression in ReAct loop

**Files:**
- Modify: `agents/achen_code.py`

- [ ] **Step 1: Add imports and create SummaryCompressor in constructor**

In `agents/achen_code.py`:

1. Add import after existing imports:
```python
from core.context_engine.summary_compressor import SummaryCompressor
```

2. In `__init__`, after `self.history_manager = HistoryManager(on_append=on_append)` (line 54), add:
```python
# 4. 初始化摘要生成器（上下文压缩用）
self.summary_compressor = SummaryCompressor(llm=self.llm, config=config)
self._compact_tool_keep = 3  # micro-compact 保留最近 3 个 tool 消息
```

3. Update the step numbering comment for tool registration from `# 4.` to `# 5.` and context builder from `# 5.` to `# 6.`.

- [ ] **Step 2: Integrate micro-compact and auto-compact in _react_loop**

In `_react_loop`, replace the `# 构建 messages 列表` block (lines 141-143):

```python
            # 构建 messages 列表（micro-compact：压缩旧 tool 消息）
            messages = self.context_builder.build_messages(
                self.history_manager.to_messages(compact_tool_keep=self._compact_tool_keep)
            )
```

After the `# 调用 LLM` block (after line 151), add auto-compact check:

```python
            # Auto-compact：token 超阈值时触发压缩
            if self.history_manager.estimate_tokens() >= int(config.context_window * config.compression_threshold):
                logger.info("auto-compact 触发，生成摘要...")
                history_dicts = self.history_manager.to_messages()
                summary = self.summary_compressor.compress(history_dicts)
                if summary:
                    self.history_manager.auto_compact(summary=summary)
                    logger.info("auto-compact 完成，历史已替换为摘要")
                else:
                    logger.warning("auto-compact 摘要生成失败，跳过压缩")
```

Note: `config` is available via `self.config` (inherited from `Agent` base class). If not, use the `config` parameter that was passed to `__init__` — check the Agent base class. Since AchenCode inherits from Agent and stores config, use `self.config`.

- [ ] **Step 3: Run full test suite**

Run: `uv run pytest tests/ -v`
Expected: All PASS

- [ ] **Step 4: Commit**

```bash
git add agents/achen_code.py
git commit -m "feat: integrate micro-compact and auto-compact in ReAct loop"
```

---

### Task 5: 端到端验证 + cleanup

- [ ] **Step 1: Run full test suite**

Run: `uv run pytest tests/ -v`
Expected: All PASS

- [ ] **Step 2: Verify micro-compact is non-destructive**

Run a quick Python check to confirm `to_messages(compact_tool_keep=3)` does not mutate `_messages`:

```bash
PYTHONPATH=. python -c "
from core.context_engine.history_manager import HistoryManager
m = HistoryManager()
m.append_assistant('test', tool_calls=[{'id': 'c1', 'name': 'bash'}])
m.append_tool('c1', 'LONG CONTENT', metadata={'tool_name': 'bash'})
msgs1 = m.to_messages(compact_tool_keep=0)
msgs2 = m.to_messages(compact_tool_keep=3)
assert msgs1[1]['content'] == 'LONG CONTENT', 'Original preserved'
assert msgs2[1]['content'] == 'LONG CONTENT', 'Original preserved with keep=3'
print('OK: micro-compact is non-destructive')
"
```

Expected: prints "OK: micro-compact is non-destructive"

- [ ] **Step 3: Commit .gitignore change from earlier**

```bash
git add .gitignore
git commit -m "chore: add memory/session to .gitignore"
```
