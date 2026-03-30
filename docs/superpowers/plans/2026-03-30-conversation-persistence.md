# Conversation Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add real-time JSONL persistence of conversation messages via an `on_append` callback in HistoryManager.

**Architecture:** `TranscriptWriter` appends messages to `memory/session/{id}/messages.jsonl`. `HistoryManager` accepts an `on_append` callback, calling it after every `append_*`. `main.py` creates the writer and threads the callback through `AchenCode(on_append=...)` to `HistoryManager(on_append=...)`.

**Tech Stack:** Python 3.10+, pytest, JSONL

---

### Task 1: TranscriptWriter

**Files:**
- Create: `session/__init__.py`
- Create: `session/transcript.py`
- Create: `tests/test_transcript_writer.py`

- [ ] **Step 1: Create `session/__init__.py`**

```python
```

(empty init file)

- [ ] **Step 2: Write failing tests for TranscriptWriter**

Create `tests/test_transcript_writer.py`:

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/test_transcript_writer.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'session'`

- [ ] **Step 4: Implement TranscriptWriter**

Create `session/transcript.py`:

```python
"""对话 transcript 持久化

将对话消息实时追加写入 JSONL 文件。
"""

import json
from pathlib import Path
from core.message import Message


class TranscriptWriter:
    """JSONL 文件追加写入器"""

    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, message: Message) -> None:
        """追加一条消息到 JSONL"""
        line = message.to_dict()
        line["timestamp"] = message.timestamp.isoformat()
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_transcript_writer.py -v`
Expected: All 6 tests PASS

- [ ] **Step 6: Commit**

```bash
git add session/__init__.py session/transcript.py tests/test_transcript_writer.py
git commit -m "feat: add TranscriptWriter for JSONL conversation persistence"
```

---

### Task 2: HistoryManager on_append 回调

**Files:**
- Modify: `core/context_engine/history_manager.py:1-27` (constructor)
- Modify: `core/context_engine/history_manager.py:28-41` (append_user)
- Modify: `core/context_engine/history_manager.py:43-66` (append_assistant)
- Modify: `core/context_engine/history_manager.py:68-90` (append_tool)
- Modify: `tests/test_history_manager.py` (add callback tests)

- [ ] **Step 1: Write failing tests for on_append callback**

Add to `tests/test_history_manager.py`:

```python
def test_on_append_called_on_user_message():
    """on_append 在 append_user 时被调用"""
    calls = []

    def callback(msg):
        calls.append(msg)

    manager = HistoryManager(on_append=callback)
    msg = manager.append_user("Hello")

    assert len(calls) == 1
    assert calls[0].content == "Hello"
    assert calls[0].role == "user"


def test_on_append_called_on_assistant_message():
    """on_append 在 append_assistant 时被调用"""
    calls = []

    manager = HistoryManager(on_append=calls.append)
    manager.append_assistant("Hi", tool_calls=[{"id": "call_1"}])

    assert len(calls) == 1
    assert calls[0].role == "assistant"


def test_on_append_called_on_tool_message():
    """on_append 在 append_tool 时被调用"""
    calls = []

    manager = HistoryManager(on_append=calls.append)
    manager.append_tool(tool_call_id="call_1", content="Done")

    assert len(calls) == 1
    assert calls[0].role == "tool"


def test_on_append_none_does_not_break():
    """on_append=None 时不影响现有行为"""
    manager = HistoryManager()
    msg = manager.append_user("Hello")

    assert msg.content == "Hello"
    assert len(manager) == 1


def test_existing_tests_still_pass_without_on_append():
    """不传 on_append 时现有测试不受影响"""
    manager = HistoryManager()
    manager.append_user("Hello")
    manager.append_assistant("Hi")

    assert len(manager) == 2
    assert manager.to_messages()[0]["content"] == "Hello"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_history_manager.py -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'on_append'`

- [ ] **Step 3: Add on_append to HistoryManager**

In `core/context_engine/history_manager.py`:

1. Update imports (line 9):
```python
from typing import List, Dict, Any, Optional, Callable
```

2. Update `__init__` (line 24-26):
```python
def __init__(self, on_append: Optional[Callable[[Message], None]] = None):
    """初始化历史管理器"""
    self._messages: List[Message] = []
    self._on_append = on_append
```

3. Update `append_user` — add after line 40 (`self._messages.append(msg)`):
```python
    if self._on_append:
        self._on_append(msg)
```

4. Update `append_assistant` — add after line 65 (`self._messages.append(msg)`):
```python
    if self._on_append:
        self._on_append(msg)
```

5. Update `append_tool` — add after line 89 (`self._messages.append(msg)`):
```python
    if self._on_append:
        self._on_append(msg)
```

- [ ] **Step 4: Run all history manager tests**

Run: `pytest tests/test_history_manager.py -v`
Expected: All tests PASS (original + new)

- [ ] **Step 5: Commit**

```bash
git add core/context_engine/history_manager.py tests/test_history_manager.py
git commit -m "feat: add on_append callback to HistoryManager for persistence"
```

---

### Task 3: AchenCode on_append 透传

**Files:**
- Modify: `agents/achen_code.py:34-41` (constructor signature)
- Modify: `agents/achen_code.py:52-53` (HistoryManager creation)

- [ ] **Step 1: Modify AchenCode constructor**

In `agents/achen_code.py`:

1. Add `Callable` to the typing import (line 4):
```python
from typing import Optional, Callable
```

2. Update constructor signature (line 34-41):
```python
def __init__(
    self,
    name: str,
    llm: HelloAgentsLLM,
    project_root: Path,
    config: Optional[Config] = None,
    system_prompt: Optional[str] = None,
    on_append: Optional[Callable] = None,
):
```

3. Update HistoryManager creation (line 52-53):
```python
# 3. 初始化历史管理器
self.history_manager = HistoryManager(on_append=on_append)
```

- [ ] **Step 2: Run existing tests to verify no breakage**

Run: `pytest tests/ -v -k "history"`
Expected: All PASS

- [ ] **Step 3: Commit**

```bash
git add agents/achen_code.py
git commit -m "feat: add on_append passthrough in AchenCode"
```

---

### Task 4: main.py 集成

**Files:**
- Modify: `main.py:1-10` (imports)
- Modify: `main.py:38-52` (argparse — add --session-id)
- Modify: `main.py:76-87` (agent creation — add transcript setup)

- [ ] **Step 1: Add imports and session_id helper**

In `main.py`, add after existing imports (line 9):

```python
from datetime import datetime
from session.transcript import TranscriptWriter
```

Add a helper function before `main()`:

```python
def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"
```

- [ ] **Step 2: Add --session-id CLI argument**

In `main()`, after the `--temperature` line (line 50), add:

```python
# Session 配置
parser.add_argument("--session-id", default=None, help="恢复历史 session ID")
```

- [ ] **Step 3: Create TranscriptWriter and pass to Agent**

In `main()`, replace the agent creation block (lines 76-87) with:

```python
# ========================================================================
# 3. 创建 TranscriptWriter（对话持久化）
# ========================================================================
sessions_dir = Path(PROJECT_ROOT) / "memory" / "session"
session_id = args.session_id or generate_session_id()
transcript_path = sessions_dir / session_id / "messages.jsonl"
transcript_writer = TranscriptWriter(file_path=transcript_path)
logger.info(f"Session: {session_id}, transcript: {transcript_path}")

# ========================================================================
# 4. 创建 Agent
# ========================================================================
agent = AchenCode(
    name=args.name,
    llm=llm,
    config=config,
    project_root=PROJECT_ROOT,
    system_prompt=args.system,
    on_append=transcript_writer.append,
)
logger.info(f"Agent 初始化完成: {agent.name}")
```

- [ ] **Step 4: Run the agent manually to verify**

Run: `PYTHONPATH=. python main.py --help`
Expected: `--session-id` appears in help output

Run: `PYTHONPATH=. python main.py`
Expected: `Session: ...` and `transcript: memory/session/.../messages.jsonl` in log output, and file is created

- [ ] **Step 5: Commit**

```bash
git add main.py
git commit -m "feat: integrate TranscriptWriter in main.py with --session-id flag"
```

---

### Task 5: 端到端验证

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/ -v`
Expected: All PASS

- [ ] **Step 2: Add memory/session to .gitignore**

If `.gitignore` exists, add:

```
memory/session/
```

If not, create `.gitignore` with that line.

- [ ] **Step 3: Final commit**

```bash
git add .gitignore
git commit -m "chore: add memory/session to .gitignore"
```
