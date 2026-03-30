# Slash 命令系统实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 AchenCode 添加 8 个 slash 命令（/help /status /skills /compact /rollback /resume /clear /quit），采用注册表模式，集成到 main.py REPL 循环。

**Architecture:** 注册表在 `cli/slash_commands.py`，每个命令一个函数在 `cli/commands/` 下。SlashContext 持有 agent/config/session_id/transcript_writer（可变，支持 session 切换）。main.py 的 REPL 循环先调用 dispatch()，返回 True 则跳过 agent.run()。后端只改两处：HistoryManager 新增 rebuild() 和 set_on_append()，AchenCode 新增 manual_compact()。

**Tech Stack:** Python 3.10+, pytest, prompt_toolkit

---

### Task 1: 后端改动 — HistoryManager.rebuild() 和 set_on_append()

**Files:**
- Modify: `core/context_engine/history_manager.py:176-182`
- Modify: `tests/test_history_manager.py`

- [ ] **Step 1: Write failing tests**

Add to `tests/test_history_manager.py`:

```python
def test_rebuild_replaces_messages_without_callback():
    """rebuild 批量替换消息且不触发 on_append"""
    calls = []
    manager = HistoryManager(on_append=calls.append)
    manager.append_user("old message")

    new_msgs = [Message(content="new1", role="user"), Message(content="new2", role="assistant")]
    manager.rebuild(new_msgs)

    assert len(manager) == 2
    assert manager.get_messages()[0].content == "new1"
    # on_append 只在原始 append 时触发过 1 次，rebuild 不触发
    assert len(calls) == 1


def test_set_on_append_updates_callback():
    """set_on_append 更新回调函数"""
    calls_old = []
    calls_new = []
    manager = HistoryManager(on_append=calls_old.append)

    manager.set_on_append(calls_new.append)
    manager.append_user("test")

    assert len(calls_old) == 0
    assert len(calls_new) == 1


def test_rebuild_with_empty_list():
    """rebuild 空列表清空消息"""
    manager = HistoryManager()
    manager.append_user("test")
    manager.append_assistant("response")

    manager.rebuild([])
    assert len(manager) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_history_manager.py -v -k "rebuild or set_on_append"`
Expected: FAIL — `AttributeError: 'HistoryManager' object has no attribute 'rebuild'`

- [ ] **Step 3: Implement rebuild() and set_on_append()**

In `core/context_engine/history_manager.py`, add after `clear()` (line 178):

```python
def rebuild(self, messages: List[Message]) -> None:
    """批量重建消息列表（不触发 on_append，用于 /rollback 和 /resume）"""
    self._messages.clear()
    self._messages.extend(messages)

def set_on_append(self, callback: Optional[Callable[[Message], None]]) -> None:
    """更新 on_append 回调（session 切换时使用）"""
    self._on_append = callback
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_history_manager.py -v`
Expected: All PASS (original + new)

- [ ] **Step 5: Commit**

```bash
git add core/context_engine/history_manager.py tests/test_history_manager.py
git commit -m "feat: add rebuild() and set_on_append() to HistoryManager"
```

---

### Task 2: 后端改动 — AchenCode.manual_compact()

**Files:**
- Modify: `agents/achen_code.py:233`
- Create: `tests/test_achen_code.py`

- [ ] **Step 1: Write failing test**

Create `tests/test_achen_code.py`:

```python
"""AchenCode agent 测试"""

import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path


@pytest.fixture
def mock_llm():
    llm = MagicMock()
    llm.provider = "test"
    llm.model = "test-model"
    return llm


@pytest.fixture
def config():
    from core.config import Config
    return Config(
        llm_provider="test",
        llm_model_id="test",
        llm_api_key="test",
        llm_base_url="http://test",
        summary_timeout=10,
    )


class TestAchenCodeManualCompact:
    def test_manual_compact_returns_true_on_success(self, mock_llm, config, tmp_path):
        """manual_compact 压缩成功返回 True"""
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
        """manual_compact 摘要失败返回 False"""
        with patch("agents.achen_code.SkillLoader"), \
             patch("agents.achen_code.ContextBuilder"):
            agent = AchenCode(
                name="test", llm=mock_llm,
                project_root=tmp_path, config=config,
            )
            agent.summary_compressor.compress = MagicMock(return_value=None)

            result = agent.manual_compact()

            assert result is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_achen_code.py -v`
Expected: FAIL — `AttributeError: 'AchenCode' object has no attribute 'manual_compact'`

- [ ] **Step 3: Implement manual_compact()**

In `agents/achen_code.py`, add after `run()` (line 114):

```python
def manual_compact(self) -> bool:
    """手动触发上下文压缩（/compact 命令用）"""
    history_dicts = self.history_manager.to_messages()
    summary = self.summary_compressor.compress(history_dicts)
    if summary:
        self.history_manager.auto_compact(summary=summary)
        return True
    return False
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_achen_code.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add agents/achen_code.py tests/test_achen_code.py
git commit -m "feat: add manual_compact() to AchenCode"
```

---

### Task 3: Slash 命令注册表

**Files:**
- Create: `cli/__init__.py`
- Create: `cli/commands/__init__.py`
- Create: `cli/slash_commands.py`
- Create: `cli/session_utils.py`
- Create: `tests/test_slash_commands.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_slash_commands.py`:

```python
"""Slash 命令注册表测试"""

import pytest
from unittest.mock import MagicMock
from cli.slash_commands import register, dispatch, get_all


class TestSlashCommandsRegistry:
    def test_register_and_get_all(self):
        """注册命令后 get_all 能返回"""
        handler = MagicMock()
        register("test", handler, "测试命令")

        entries = get_all()
        assert any(e.name == "test" for e in entries)

    def test_dispatch_calls_handler(self):
        """dispatch 匹配命令后调用 handler"""
        handler = MagicMock()
        register("test_cmd", handler, "desc")

        context = MagicMock()
        result = dispatch("/test_cmd", context)

        assert result is True
        handler.assert_called_once_with(context, "")

    def test_dispatch_passes_args(self):
        """dispatch 将命令名后的内容作为 args 传入"""
        handler = MagicMock()
        register("cmd", handler, "desc")

        context = MagicMock()
        dispatch("/cmd some args here", context)

        handler.assert_called_once_with(context, "some args here")

    def test_dispatch_returns_false_for_unknown(self):
        """dispatch 对未知命令返回 False"""
        result = dispatch("/unknown_cmd", MagicMock())
        assert result is False

    def test_dispatch_returns_false_for_non_slash(self):
        """dispatch 对非 / 开头的输入返回 False"""
        result = dispatch("hello world", MagicMock())
        assert result is False

    def test_dispatch_empty_string(self):
        """dispatch 对空字符串返回 False"""
        result = dispatch("", MagicMock())
        assert result is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_slash_commands.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'cli'`

- [ ] **Step 3: Create cli package and implement registry**

Create `cli/__init__.py` (empty), `cli/commands/__init__.py` (empty).

Create `cli/session_utils.py`（共享的 session 工具函数，避免在多个命令中重复）：

```python
"""Session 工具函数（slash 命令共享）"""

from datetime import datetime
from pathlib import Path
from session.transcript import TranscriptWriter
from cli.slash_commands import SlashContext


def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"


def switch_session(context: SlashContext, session_id: str, transcript_path: Path) -> None:
    """切换到指定 session：创建 TranscriptWriter，更新 context 和 on_append"""
    new_writer = TranscriptWriter(file_path=transcript_path)
    context.transcript_writer = new_writer
    context.session_id = session_id
    context.agent.history_manager.set_on_append(new_writer.append)


def switch_to_new_session(context: SlashContext) -> str:
    """切换到新的空 session，返回新 session_id"""
    new_id = generate_session_id()
    transcript_path = context.sessions_dir / new_id / "messages.jsonl"
    switch_session(context, new_id, transcript_path)
    return new_id
```

Create `cli/slash_commands.py`:

```python
"""Slash 命令注册表"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional


@dataclass
class SlashEntry:
    """已注册的命令条目"""
    name: str
    handler: Callable
    description: str


# 类型别名
SlashHandler = Callable[["SlashContext", str], None]


class SlashContext:
    """命令执行上下文（可变，支持 session 切换）"""

    def __init__(self, agent, config, session_id: str, transcript_writer, sessions_dir):
        self.agent = agent
        self.config = config
        self.session_id = session_id
        self.transcript_writer = transcript_writer
        self.sessions_dir = sessions_dir


_registry: Dict[str, SlashEntry] = {}


def register(name: str, handler: SlashHandler, description: str) -> None:
    """注册一个 slash 命令"""
    _registry[name] = SlashEntry(name=name, handler=handler, description=description)


def dispatch(user_input: str, context: SlashContext) -> bool:
    """
    分派用户输入到对应的 slash 命令

    Args:
        user_input: 用户原始输入
        context: 命令执行上下文

    Returns:
        True 表示已处理，False 表示不是 slash 命令
    """
    if not user_input.startswith("/"):
        return False

    parts = user_input.strip().split(None, 1)
    if not parts:
        return False

    cmd_name = parts[0]
    args = parts[1] if len(parts) > 1 else ""

    entry = _registry.get(cmd_name)
    if entry is None:
        return False

    entry.handler(context, args)
    return True


def get_all() -> List[SlashEntry]:
    """获取所有已注册的命令"""
    return list(_registry.values())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_slash_commands.py -v`
Expected: All 6 PASS

- [ ] **Step 5: Commit**

```bash
git add cli/ tests/test_slash_commands.py
git commit -m "feat: add slash command registry (SlashContext, register, dispatch)"
```

---

### Task 4: 简单命令 — /help /status /skills /quit

**Files:**
- Create: `cli/commands/help_cmd.py`
- Create: `cli/commands/status_cmd.py`
- Create: `cli/commands/skills_cmd.py`
- Create: `cli/commands/quit_cmd.py`

- [ ] **Step 1: Implement /help**

Create `cli/commands/help_cmd.py`:

```python
""" /help 命令 """

from cli.slash_commands import SlashContext, register, get_all


def run(context: SlashContext, args: str) -> None:
    entries = get_all()
    print("\n可用命令：")
    for entry in entries:
        print(f"  {entry.name:<14} {entry.description}")
    print()


register("help", run, "显示所有可用命令")
```

- [ ] **Step 2: Implement /status**

Create `cli/commands/status_cmd.py`:

```python
""" /status 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    hm = context.agent.history_manager
    print(f"\n  LLM:     {context.config.llm_provider}/{context.config.llm_model_id}")
    print(f"  Session: {context.session_id}")
    print(f"  Messages:{len(hm)}")
    print(f"  Tokens:  ~{hm.estimate_tokens()}\n")


register("status", run, "显示当前状态（LLM、session、消息数、token）")
```

- [ ] **Step 3: Implement /skills**

Create `cli/commands/skills_cmd.py`:

```python
""" /skills 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    skills = context.agent.skill_loader.get_all_skills()
    if not skills:
        print("\n没有可用的技能。\n")
        return

    print("\n可用技能：")
    for name, skill in skills.items():
        print(f"  {name:<20} {skill.description}")
    print()


register("skills", run, "列出所有可用技能")
```

- [ ] **Step 4: Implement /quit**

Create `cli/commands/quit_cmd.py`:

```python
""" /quit 命令 """

import sys
from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    print("\n👋 再见！\n")
    sys.exit(0)


register("quit", run, "退出程序")


register("exit", run, "退出程序")


register("q", run, "退出程序")
```

- [ ] **Step 5: Commit**

```bash
git add cli/commands/help_cmd.py cli/commands/status_cmd.py cli/commands/skills_cmd.py cli/commands/quit_cmd.py
git commit -m "feat: add /help /status /skills /quit commands"
```

---

### Task 5: Session 切换命令 — /clear

**Files:**
- Create: `cli/commands/clear_cmd.py`

- [ ] **Step 1: Implement /clear**

Create `cli/commands/clear_cmd.py`:

```python
""" /clear 命令 """

from cli.slash_commands import SlashContext, register
from cli.session_utils import switch_to_new_session


def run(context: SlashContext, args: str) -> None:
    context.agent.history_manager.clear()
    new_id = switch_to_new_session(context)
    print(f"\n会话已清空，新 session: {new_id}\n")


register("clear", run, "清空当前会话，创建新 session")
```

- [ ] **Step 2: Commit**

```bash
git add cli/commands/clear_cmd.py
git commit -m "feat: add /clear command with session switch"
```

---

### Task 6: /compact 命令

**Files:**
- Create: `cli/commands/compact_cmd.py`

- [ ] **Step 1: Implement /compact**

Create `cli/commands/compact_cmd.py`:

```python
""" /compact 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    hm = context.agent.history_manager
    if len(hm) == 0:
        print("\n当前没有消息，无需压缩。\n")
        return

    print("正在生成摘要...")
    success = context.agent.manual_compact()
    if success:
        print(f"压缩完成。当前消息数: {len(hm)}\n")
    else:
        print("压缩失败（摘要生成超时或出错）。\n")


register("compact", run, "手动触发上下文压缩")
```

- [ ] **Step 2: Commit**

```bash
git add cli/commands/compact_cmd.py
git commit -m "feat: add /compact command"
```

---

### Task 7: /rollback 命令

**Files:**
- Create: `cli/commands/rollback_cmd.py`
- Create: `session/transcript_reader.py`

- [ ] **Step 1: Implement TranscriptReader**

Create `session/transcript_reader.py`:

```python
"""JSONL transcript 读取器"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from core.message import Message


def read_messages(file_path: Path) -> List[Message]:
    """从 JSONL 文件读取所有消息为 Message 对象列表"""
    messages = []
    if not file_path.exists():
        return messages

    for line in file_path.read_text(encoding="utf-8").strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        data = json.loads(line)
        msg = Message(
            content=data.get("content", ""),
            role=data.get("role", "user"),
        )
        messages.append(msg)
    return messages


def format_message_list(messages: List[Message]) -> str:
    """格式化消息列表为可显示的文本"""
    lines = []
    for i, msg in enumerate(messages, 1):
        ts = msg.timestamp.strftime("%H:%M:%S") if msg.timestamp else "??:??:??"
        content_preview = msg.content[:50].replace("\n", " ")
        if len(msg.content) > 50:
            content_preview += "..."
        role = msg.role
        lines.append(f"  {i:>3}. [{role:<10}] {ts}  {content_preview}")
    return "\n".join(lines)
```

- [ ] **Step 2: Implement /rollback**

Create `cli/commands/rollback_cmd.py`:

```python
""" /rollback 命令 """

from session.transcript_reader import read_messages, format_message_list
from cli.slash_commands import SlashContext, register
from cli.session_utils import switch_to_new_session


def run(context: SlashContext, args: str) -> None:
    # 1. 读取当前 transcript
    messages = read_messages(context.transcript_writer.file_path)
    if not messages:
        print("\n当前 session 没有消息。\n")
        return

    # 2. 显示消息列表
    print(f"\n当前 session: {context.session_id} ({len(messages)} 条消息)")
    print(format_message_list(messages))
    print("\n输入行号回退（0 取消）: ", end="", flush=True)

    try:
        choice = input().strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。\n")
        return

    # 3. 解析选择
    try:
        line_num = int(choice)
    except ValueError:
        print("无效输入。\n")
        return

    if line_num <= 0:
        print("已取消。\n")
        return

    if line_num > len(messages):
        print(f"无效行号，最大为 {len(messages)}。\n")
        return

    # 4. 重建 HistoryManager
    selected_messages = messages[:line_num]
    context.agent.history_manager.rebuild(selected_messages)

    # 5. 创建新 session
    new_id = switch_to_new_session(context)

    print(f"\n已回退到第 {line_num} 条消息。新 session: {new_id}\n")


register("rollback", run, "回退到历史消息点，创建新 session")
```

- [ ] **Step 3: Commit**

```bash
git add cli/commands/rollback_cmd.py session/transcript_reader.py
git commit -m "feat: add /rollback command with transcript reader"
```

---

### Task 8: /resume 命令（交互式 session 选择）

**Files:**
- Create: `cli/commands/resume_cmd.py`

- [ ] **Step 1: Implement /resume**

Create `cli/commands/resume_cmd.py`:

```python
""" /resume 命令 — 交互式 session 选择 """

from session.transcript_reader import read_messages
from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    # 1. 扫描所有 session
    if not context.sessions_dir.exists():
        print("\n没有历史 session。\n")
        return

    session_dirs = sorted(
        [d for d in context.sessions_dir.iterdir() if d.is_dir()],
        key=lambda d: d.name,
        reverse=True,
    )

    if not session_dirs:
        print("\n没有历史 session。\n")
        return

    # 排除当前 session
    session_dirs = [d for d in session_dirs if d.name != context.session_id]
    if not session_dirs:
        print("\n没有其他历史 session。\n")
        return

    # 2. 构建选择列表
    choices = []
    for session_dir in session_dirs:
        jsonl_path = session_dir / "messages.jsonl"
        messages = read_messages(jsonl_path)
        last_msg = ""
        if messages:
            last_msg = messages[-1].content[:40].replace("\n", " ")
            if len(messages[-1].content) > 40:
                last_msg += "..."
        choices.append((session_dir.name, len(messages), last_msg, jsonl_path))

    # 3. 显示列表
    print(f"\n选择要恢复的 session（最新在前）：")
    for i, (sid, count, last, _) in enumerate(choices):
        print(f"  {i + 1}. {sid}  ({count}条)  最后: {last}")
    print(f"\n输入序号恢复（0 取消）: ", end="", flush=True)

    try:
        choice = input().strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。\n")
        return

    try:
        idx = int(choice) - 1
    except ValueError:
        print("无效输入。\n")
        return

    if idx < 0:
        print("已取消。\n")
        return

    if idx >= len(choices):
        print(f"无效序号，最大为 {len(choices)}。\n")
        return

    # 4. 加载选中的 session
    session_id, _, _, jsonl_path = choices[idx]
    messages = read_messages(jsonl_path)

    if not messages:
        print(f"\nSession {session_id} 没有消息。\n")
        return

    # 5. 重建 HistoryManager
    context.agent.history_manager.rebuild(messages)

    # 6. 切换 TranscriptWriter（追加写入原文件）
    from cli.session_utils import switch_session
    switch_session(context, session_id, jsonl_path)

    print(f"\n已恢复到 session: {session_id}（{len(messages)} 条消息）\n")


register("resume", run, "恢复到历史 session（交互式选择）")
```

- [ ] **Step 2: Commit**

```bash
git add cli/commands/resume_cmd.py
git commit -m "feat: add /resume command with interactive session selection"
```

---

### Task 9: main.py 集成 + prompt_toolkit 输入

**Files:**
- Modify: `main.py`

- [ ] **Step 1: Add prompt_toolkit dependency**

Run: `uv add prompt-toolkit`

- [ ] **Step 2: Rewrite main.py REPL loop**

Replace the entire `main.py` with:

```python
"""AchenCode CLI 入口"""

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Optional

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 确保能找到 .env
if (Path(PROJECT_ROOT) / ".env").exists():
    from dotenv import load_dotenv
    load_dotenv(Path(PROJECT_ROOT) / ".env")

from core.config import Config
from core.llm import HelloAgentsLLM
from core.exceptions import HelloAgentsException
from agents.achen_code import AchenCode
from session.transcript import TranscriptWriter
from datetime import datetime
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

from cli.slash_commands import SlashContext, dispatch

# 导入所有命令（触发 register）
import cli.commands.help_cmd      # noqa: F401
import cli.commands.status_cmd     # noqa: F401
import cli.commands.skills_cmd     # noqa: F401
import cli.commands.compact_cmd    # noqa: F401
import cli.commands.rollback_cmd   # noqa: F401
import cli.commands.resume_cmd     # noqa: F401
import cli.commands.clear_cmd      # noqa: F401
import cli.commands.quit_cmd       # noqa: F401

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def print_banner():
    """打印启动横幅"""
    print("\n" + "="*60)
    print("🤖 AchenCode - 交互式编程助手")
    print("="*60)
    print("\n输入你的任务，输入 /help 查看命令\n")


def generate_session_id() -> str:
    """生成 session ID：YYYYMMDD_HHMMSS_短hash"""
    now = datetime.now()
    hash_suffix = str(hash(now.microsecond))[-6:]
    return now.strftime("%Y%m%d_%H%M%S") + f"_{hash_suffix}"


def main():
    parser = argparse.ArgumentParser(description="AchenCode - AI 编程代理")

    # Agent 配置
    parser.add_argument("--name", default="achen", help="agent 名称")
    parser.add_argument("--system", default=None, help="系统提示词（覆盖默认）")

    # LLM 配置（支持覆盖环境变量）
    parser.add_argument("--provider", default=None, help="LLM 提供商（覆盖 LLM_PROVIDER）")
    parser.add_argument("--model", default=None, help="模型名称（覆盖 LLM_MODEL_ID）")
    parser.add_argument("--api-key", default=None, help="API 密钥（覆盖 LLM_API_KEY）")
    parser.add_argument("--base-url", default=None, help="API 基础 URL（覆盖 LLM_BASE_URL）")
    parser.add_argument("--temperature", type=float, default=None, help="温度参数（覆盖 TEMPERATURE）")

    args = parser.parse_args()

    try:
        # ========================================================================
        # 1. 加载配置
        # ========================================================================
        config = Config.from_env()

        # ========================================================================
        # 2. 初始化 LLM（支持参数覆盖）
        # ========================================================================
        try:
            llm = HelloAgentsLLM(
                model=args.model,
                api_key=args.api_key,
                base_url=args.base_url,
                provider=args.provider,
                temperature=args.temperature if args.temperature is not None else config.temperature,
            )
            logger.info(f"LLM 初始化成功: {llm.provider}/{llm.model}")
        except Exception as e:
            logger.error(f"LLM 初始化失败: {e}")
            sys.exit(1)

        # ========================================================================
        # 3. 创建 TranscriptWriter（对话持久化）
        # ========================================================================
        sessions_dir = Path(PROJECT_ROOT) / "memory" / "session"
        session_id = generate_session_id()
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

        # ========================================================================
        # 5. 创建 SlashContext 和 PromptSession
        # ========================================================================
        slash_ctx = SlashContext(
            agent=agent,
            config=config,
            session_id=session_id,
            transcript_writer=transcript_writer,
            sessions_dir=sessions_dir,
        )

        prompt_session = PromptSession(
            history=FileHistory(str(Path(PROJECT_ROOT) / ".chat_history"))
        )

        # ========================================================================
        # 6. 交互式模式
        # ========================================================================
        print_banner()

        while True:
            try:
                user_input = prompt_session.prompt(">>> ").strip()

                if not user_input:
                    continue

                # Slash 命令分派
                if dispatch(user_input, slash_ctx):
                    continue

                # 执行 Agent 任务
                logger.info(f"用户输入: {user_input[:60]}...")
                result = agent.run(user_input)

                print(f"\n{'='*60}")
                print("✅ 完成")
                print(f"{'='*60}")
                print(f"\n{result}\n")

            except KeyboardInterrupt:
                print("\n\n👋 再见！\n")
                break
            except HelloAgentsException as e:
                print(f"\n❌ 错误: {e}\n")
            except Exception as e:
                logger.exception("未预期的错误")
                print(f"\n❌ 未预期的错误: {e}\n")

    except HelloAgentsException as e:
        print(f"\n❌ 错误: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Add .chat_history to .gitignore**

In `.gitignore`, add:

```
.chat_history
```

- [ ] **Step 4: Run full test suite**

Run: `uv run pytest tests/ -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add main.py .gitignore pyproject.toml uv.lock
git commit -m "feat: integrate slash commands in main.py with prompt_toolkit input"
```

---

### Task 10: 端到端验证

- [ ] **Step 1: Run full test suite**

Run: `uv run pytest tests/ -v`
Expected: All PASS

- [ ] **Step 2: Manual smoke test**

Run: `PYTHONPATH=. python main.py`

Test each command:
1. `/help` — should list all 8 commands
2. `/status` — should show LLM, session, messages, tokens
3. `/skills` — should list available skills
4. `/clear` — should clear and show new session ID
5. `/compact` — should say "no messages" (since just cleared)
6. `/quit` — should exit
7. Enter a task, then `/rollback` — should show messages, accept line number
8. After rollback, `/resume` — should show previous sessions

- [ ] **Step 3: Commit if any fixes needed**

```bash
git add -A
git commit -m "fix: address issues found during smoke test"
```
