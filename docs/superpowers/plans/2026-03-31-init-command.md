# /init 命令与 CODE_LAW 注入 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 `/init` 命令生成 CODE_LAW.md，并在 ContextBuilder 中将 CODE_LAW.md 作为 L2 层注入上下文。

**Architecture:** 在 `main.py` slash command 链中新增 `/init` 分支，将生成提示词作为用户输入注入 ReAct 循环。在 `context_builder.py` 中新增 `_load_code_law()` 方法，每次 `build_messages()` 时从磁盘读取 CODE_LAW.md（mtime 缓存），插入 L1 和 L3 之间。

**Tech Stack:** Python, Rich UI, prompt_toolkit

---

### Task 1: 新建 CODE_LAW 生成提示词

**Files:**
- Create: `prompts/agents_prompts/init_prompt.py`

- [ ] **Step 1: 创建生成提示词文件**

```python
"""CODE_LAW.md 生成提示词"""

CODE_LAW_GENERATION_PROMPT = """请分析当前项目，生成一个 CODE_LAW.md 文件到项目根目录，作为这个项目的贡献指南。

## 要求

- 标题为「项目规则」
- 使用 Markdown 格式，200-400 字为佳
- 内容简短、直接、具体到本项目
- 适当提供示例（命令、路径、命名模式）

## 建议包含的章节

### 项目结构
- 概述目录布局（源码、测试、配置等位置）

### 构建、测试与开发命令
- 列出常用命令（安装依赖、运行、测试、构建等）
- 简要说明每个命令的作用

### 代码风格与命名规范
- 缩进规则、语言特定的风格偏好
- 命名规范（类、函数、变量等）
- 如有格式化/lint 工具，说明如何使用

### 测试指南
- 测试框架和覆盖率要求
- 测试命名约定和运行方式

### 提交规范
- 提交消息格式约定
- PR 要求

## 实现方式

请使用 list_files、glob、grep、read_file 等工具探索项目，然后使用 write_file 工具将 CODE_LAW.md 写到项目根目录。"""
```

- [ ] **Step 2: 验证文件可被 Python 加载**

Run: `python -c "from prompts.agents_prompts.init_prompt import CODE_LAW_GENERATION_PROMPT; print(len(CODE_LAW_GENERATION_PROMPT))"`
Expected: 打印出提示词字符数（>100）

- [ ] **Step 3: Commit**

```bash
git add prompts/agents_prompts/init_prompt.py
git commit -m "feat: add CODE_LAW generation prompt"
```

---

### Task 2: ContextBuilder 实现 L2 CODE_LAW 注入

**Files:**
- Modify: `core/context_engine/context_builder.py`
- Test: `tests/test_context_builder.py`（新建）

- [ ] **Step 1: 编写 `_load_code_law()` 的测试**

```python
"""ContextBuilder CODE_LAW 加载测试"""

import pytest
import tempfile
import shutil
import time
from pathlib import Path
from core.context_engine.context_builder import ContextBuilder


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
def builder(project_with_code_law):
    """提供 ContextBuilder 实例"""
    return ContextBuilder(
        tool_registry=None,
        project_root=str(project_with_code_law),
    )


class TestLoadCodeLaw:
    """_load_code_law() 测试"""

    def test_returns_content_when_file_exists(self, builder):
        result = builder._load_code_law()
        assert "# 项目规则" in result
        assert "这是一个测试项目" in result

    def test_returns_empty_when_file_missing(self, project_without_code_law):
        b = ContextBuilder(
            tool_registry=None,
            project_root=str(project_without_code_law),
        )
        result = b._load_code_law()
        assert result == ""

    def test_mtime_cache_returns_same_content(self, builder, project_with_code_law):
        first = builder._load_code_law()
        second = builder._load_code_law()
        assert first == second
        assert builder._cached_code_law_mtime > 0

    def test_mtime_cache_invalidates_on_change(self, builder, project_with_code_law):
        first = builder._load_code_law()
        # 修改文件
        code_law = project_with_code_law / "CODE_LAW.md"
        time.sleep(0.01)  # 确保 mtime 变化
        code_law.write_text("# 新规则\n\n已更新。", encoding="utf-8")
        second = builder._load_code_law()
        assert second != first
        assert "新规则" in second


class TestBuildMessagesL2:
    """build_messages() L2 层注入测试"""

    def test_l2_injected_when_code_law_exists(self, builder):
        messages = builder.build_messages([])
        # L2 应作为 system 消息注入（在无 history 时至少有 L1 + L2 或仅 L1）
        system_msgs = [m for m in messages if m.get("role") == "system"]
        # 至少有一条 system 消息包含 CODE_LAW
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

    def test_l2_between_l1_and_history(self, builder):
        history = [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]
        messages = builder.build_messages(history)
        # L2 应在所有 system 消息之后、第一条 user 消息之前
        last_system_idx = max(
            i for i, m in enumerate(messages) if m.get("role") == "system"
        )
        first_user_idx = next(
            i for i, m in enumerate(messages) if m.get("role") == "user"
        )
        assert last_system_idx < first_user_idx
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_context_builder.py -v`
Expected: FAIL（`_load_code_law` 方法不存在）

- [ ] **Step 3: 实现 `_load_code_law()` 和 L2 注入**

在 `context_builder.py` 中修改：

1. `__init__` 新增缓存属性：

```python
self._cached_code_law: str = ""
self._cached_code_law_mtime: float = 0.0
```

2. 新增方法（在 `_load_system_prompt` 之后）：

```python
def _load_code_law(self) -> str:
    """加载 CODE_LAW.md（带 mtime 缓存）"""
    code_law_path = self.project_root / "CODE_LAW.md"
    if not code_law_path.exists():
        return ""
    try:
        mtime = code_law_path.stat().st_mtime
    except OSError:
        return ""
    if self._cached_code_law_mtime == mtime and self._cached_code_law:
        return self._cached_code_law
    try:
        self._cached_code_law = code_law_path.read_text(encoding="utf-8")
    except OSError:
        self._cached_code_law = ""
    self._cached_code_law_mtime = mtime
    return self._cached_code_law
```

3. 修改 `build_messages()`，在 L1 和 L3 之间插入 L2：

```python
# L2: 项目规则 (CODE_LAW.md)
code_law = self._load_code_law()
if code_law:
    messages.append({
        "role": "system",
        "content": f"# 项目规则 (CODE_LAW)\n{code_law}",
    })
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_context_builder.py -v`
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add core/context_engine/context_builder.py tests/test_context_builder.py
git commit -m "feat: add L2 CODE_LAW injection in ContextBuilder"
```

---

### Task 3: 在 main.py 中实现 `/init` 斜杠命令

**Files:**
- Modify: `main.py`

- [ ] **Step 1: 添加导入**

在 `main.py` 文件顶部（其他 from imports 之后）添加：

```python
from prompts.agents_prompts.init_prompt import CODE_LAW_GENERATION_PROMPT
```

- [ ] **Step 2: 在 slash command 链中添加 `/init` 分支**

在 `/resume` 分支之后、`else` 之前插入：

```python
elif cmd_name == "/init":
    code_law_path = Path(PROJECT_ROOT) / "CODE_LAW.md"
    if code_law_path.exists():
        console.print("[warning]CODE_LAW.md 已存在。[/warning]")
        render_help_table([
            ("/init", "生成项目规则文件 CODE_LAW.md"),
            ("/help", "显示所有可用命令"),
            ("/status", "显示当前状态"),
            ("/skills", "列出所有可用技能"),
            ("/compact", "手动触发上下文压缩"),
            ("/clear", "清空当前会话"),
            ("/rollback", "回退到历史消息点"),
            ("/resume", "恢复到历史 session"),
            ("/quit, /q", "退出"),
        ])
    else:
        console.print("正在分析项目并生成 CODE_LAW.md...", style="info")
        enhanced_input = (
            CODE_LAW_GENERATION_PROMPT
            + "\n\n请使用 list_files、glob、grep、read_file 等工具探索项目，"
            f"然后使用 write_file 工具将 CODE_LAW.md 写到 {PROJECT_ROOT}。"
        )
        agent.run(enhanced_input)
        if code_law_path.exists():
            render_success("CODE_LAW.md 生成成功。")
        else:
            render_failure("CODE_LAW.md 生成失败。")
```

- [ ] **Step 3: 更新 `/help` 中的命令列表**

在 `render_help_table` 调用中添加 `/init`：

```python
render_help_table([
    ("/help", "显示所有可用命令"),
    ("/init", "生成项目规则文件 CODE_LAW.md"),
    ("/status", "显示当前状态"),
    ("/skills", "列出所有可用技能"),
    ("/compact", "手动触发上下文压缩"),
    ("/clear", "清空当前会话"),
    ("/rollback", "回退到历史消息点"),
    ("/resume", "恢复到历史 session"),
    ("/quit, /q", "退出"),
])
```

- [ ] **Step 4: 更新 `context_builder.py` 模块文档字符串**

将文件头注释中的 "L2: 项目规则（CODE_LAW.md）- 未来" 改为 "L2: 项目规则（CODE_LAW.md）"。

- [ ] **Step 5: 更新设计文档 `docs/02-上下文构建设计.md`**

将分层模型中的 L2 从"未来"更新为已实现，并更新 `ContextBuilder` 代码示例中的 L2 部分（取消注释）。

- [ ] **Step 6: Commit**

```bash
git add main.py core/context_engine/context_builder.py docs/02-上下文构建设计.md
git commit -m "feat: add /init slash command for CODE_LAW.md generation"
```

---

### Task 4: 更新 CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: 更新架构描述**

在 Module Relationships 的 `context_engine` 部分，将 `context_builder.py` 的注释更新为包含 L2 说明：

```
│    ├─ context_builder.py    # Assembles messages: system + CODE_LAW (L2) + tool descriptions + history
```

在 Key Design Decisions 中新增一条：

```
- **CODE_LAW (L2 injection)**: `ContextBuilder._load_code_law()` loads `{project_root}/CODE_LAW.md` with mtime-based caching. Injected as a `system` message between L1 (system prompt) and L3 (history). Not stored in HistoryManager — loaded fresh from disk each `build_messages()` call. Generated via `/init` slash command which reuses the ReAct loop.
```

在 Slash commands 说明中添加 `/init`：

```
- **Slash commands**: Commands: help, init, status, skills, compact, clear, rollback, resume, quit.
```

- [ ] **Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md with /init and CODE_LAW L2 layer"
```

---

### Task 5: 运行全量测试确认无回归

**Files:**
- None (verification only)

- [ ] **Step 1: 运行全部测试**

Run: `uv run pytest tests/ -v`
Expected: 全部 PASS，无回归

- [ ] **Step 2: 验证新测试**

Run: `uv run pytest tests/test_context_builder.py -v`
Expected: 7 个测试全部 PASS
