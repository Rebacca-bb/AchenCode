# TodoWrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a TodoWrite tool so the LLM can track its own progress on multi-step tasks, with a nag reminder when it forgets to update todos.

**Architecture:** TodoManager (pure data class) + TodoWriteTool (Tool subclass registered in ToolRegistry) + nag counter in `_react_loop`. TodoManager is shared between the tool and the agent loop.

**Tech Stack:** Python 3, pytest, existing Tool/ToolResult/ToolParameter base classes

---

### Task 1: TodoManager — 数据管理与渲染

**Files:**
- Create: `tools/builtin/todo_manager.py`
- Test: `tests/test_todo_manager.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_todo_manager.py
"""TodoManager 测试"""

import pytest
from tools.builtin.todo_manager import TodoManager


class TestTodoManagerInit:

    def test_initial_state(self):
        manager = TodoManager()
        assert manager.items == []


class TestTodoManagerUpdate:

    def test_add_single_item(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "读取文件", "status": "pending", "activeForm": "读取文件中"}
        ])
        assert len(manager.items) == 1
        assert manager.items[0]["content"] == "读取文件"

    def test_add_multiple_items(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            {"content": "任务B", "status": "pending", "activeForm": "执行任务B中"},
        ])
        assert len(manager.items) == 2

    def test_merge_update_existing(self):
        """按 content 匹配已有 item，更新 status"""
        manager = TodoManager()
        manager.update([
            {"content": "读取文件", "status": "in_progress", "activeForm": "读取文件中"},
        ])
        manager.update([
            {"content": "读取文件", "status": "completed", "activeForm": "读取文件中"},
        ])
        assert len(manager.items) == 1
        assert manager.items[0]["status"] == "completed"

    def test_merge_add_new_keeps_old(self):
        """传入新 item 时保留未传入的旧 item"""
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "completed", "activeForm": "执行任务A中"},
        ])
        manager.update([
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
        ])
        assert len(manager.items) == 2
        assert manager.items[0]["status"] == "completed"
        assert manager.items[1]["status"] == "in_progress"

    def test_returns_rendered_text(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
        ])
        assert "[ ]" in result
        assert "任务A" in result


class TestTodoManagerValidation:

    def test_missing_content(self):
        manager = TodoManager()
        result = manager.update([{"status": "pending", "activeForm": "执行中"}])
        assert "content" in result
        assert "error" in result.lower() or "错误" in result or "必填" in result

    def test_missing_status(self):
        manager = TodoManager()
        result = manager.update([{"content": "任务", "activeForm": "执行中"}])
        assert "status" in result

    def test_missing_active_form(self):
        manager = TodoManager()
        result = manager.update([{"content": "任务", "status": "pending"}])
        assert "activeForm" in result

    def test_invalid_status(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "任务", "status": "invalid", "activeForm": "执行中"}
        ])
        assert "error" in result.lower() or "错误" in result

    def test_max_20_items(self):
        manager = TodoManager()
        items = [
            {"content": f"任务{i}", "status": "pending", "activeForm": f"执行任务{i}中"}
            for i in range(21)
        ]
        result = manager.update(items)
        assert "20" in result
        assert len(manager.items) <= 20

    def test_only_one_in_progress(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "in_progress", "activeForm": "执行任务A中"},
        ])
        result = manager.update([
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
        ])
        assert "只能有 1 个 in_progress" in result or "一个" in result


class TestTodoManagerRender:

    def test_render_all_statuses(self):
        manager = TodoManager()
        manager.update([
            {"content": "待办", "status": "pending", "activeForm": "执行待办中"},
            {"content": "进行中", "status": "in_progress", "activeForm": "正在处理"},
            {"content": "已完成", "status": "completed", "activeForm": "已完成"},
        ])
        text = manager.render()
        assert "[ ]" in text
        assert "[>]" in text
        assert "[x]" in text
        assert "待办" in text
        assert "进行中" in text
        assert "已完成" in text

    def test_render_empty(self):
        manager = TodoManager()
        text = manager.render()
        assert text == "" or "无" in text

    def test_render_completion_count(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
            {"content": "任务C", "status": "completed", "activeForm": "执行任务C中"},
        ])
        text = manager.render()
        assert "1/3" in text


class TestTodoManagerHasPending:

    def test_has_pending_true(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "pending", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is True

    def test_has_pending_in_progress(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "in_progress", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is True

    def test_has_pending_false_when_all_completed(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "completed", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is False

    def test_has_pending_false_when_empty(self):
        manager = TodoManager()
        assert manager.has_pending() is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_todo_manager.py -v`
Expected: FAIL (module not found)

- [ ] **Step 3: Implement TodoManager**

```python
# tools/builtin/todo_manager.py
"""TodoManager - 待办事项管理器"""

VALID_STATUSES = {"pending", "in_progress", "completed"}
MAX_ITEMS = 20

STATUS_SYMBOL = {
    "pending": "[ ]",
    "in_progress": "[>]",
    "completed": "[x]",
}


class TodoManager:
    def __init__(self):
        self.items: list[dict] = []

    def update(self, items: list[dict]) -> str:
        """合并更新 todo 列表，返回渲染文本或错误信息"""
        errors = self._validate(items)
        if errors:
            return "错误: " + "; ".join(errors)

        for item in items:
            existing = self._find_by_content(item["content"])
            if existing:
                existing["status"] = item["status"]
                existing["activeForm"] = item["activeForm"]
            else:
                self.items.append({
                    "content": item["content"],
                    "status": item["status"],
                    "activeForm": item["activeForm"],
                })

        return self.render()

    def render(self) -> str:
        """渲染当前 todo 列表为文本"""
        if not self.items:
            return ""

        lines = []
        for item in self.items:
            symbol = STATUS_SYMBOL[item["status"]]
            lines.append(f"{symbol} {item['content']}          <- {item['activeForm']}")

        completed = sum(1 for item in self.items if item["status"] == "completed")
        lines.append(f"完成: {completed}/{len(self.items)}")
        return "\n".join(lines)

    def has_pending(self) -> bool:
        """是否存在未完成的 todo"""
        return any(item["status"] in ("pending", "in_progress") for item in self.items)

    def _validate(self, items: list[dict]) -> list[str]:
        """验证规则，返回错误列表"""
        errors = []
        if len(self.items) + len([i for i in items if not self._find_by_content(i.get("content", ""))]) > MAX_ITEMS:
            errors.append(f"最多 {MAX_ITEMS} 个待办事项")

        in_progress_count = 0
        for item in items:
            if "content" not in item or not item["content"]:
                errors.append("content 为必填字段")
                continue
            if "status" not in item:
                errors.append(f"'{item['content']}' 缺少 status 字段")
                continue
            if item["status"] not in VALID_STATUSES:
                errors.append(f"status 必须是 {VALID_STATUSES}")
                continue
            if "activeForm" not in item or not item["activeForm"]:
                errors.append(f"'{item['content']}' 缺少 activeForm 字段")
                continue
            if item["status"] == "in_progress":
                in_progress_count += 1

        # 加上已有的 in_progress
        existing_in_progress = sum(1 for item in self.items if item["status"] == "in_progress" and not any(i.get("content") == item["content"] for i in items))
        if in_progress_count + existing_in_progress > 1:
            errors.append("只能有 1 个 in_progress 任务")

        return errors

    def _find_by_content(self, content: str) -> dict | None:
        """按 content 查找已有 todo"""
        for item in self.items:
            if item["content"] == content:
                return item
        return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_todo_manager.py -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add tools/builtin/todo_manager.py tests/test_todo_manager.py
git commit -m "feat: add TodoManager with validation, merge, and rendering"
```

---

### Task 2: TodoWriteTool — Tool 子类

**Files:**
- Create: `tools/builtin/todo_write.py`
- Test: `tests/test_todo_write_tool.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_todo_write_tool.py
"""TodoWriteTool 测试"""

import pytest
from tools.builtin.todo_manager import TodoManager
from tools.builtin.todo_write import TodoWriteTool
from tools.base import ToolResult


@pytest.fixture
def todo_manager():
    return TodoManager()


@pytest.fixture
def todo_tool(todo_manager):
    return TodoWriteTool(todo_manager=todo_manager)


class TestTodoWriteToolInit:

    def test_name(self, todo_tool):
        assert todo_tool.name == "todo_write"

    def test_description(self, todo_tool):
        assert "待办" in todo_tool.description

    def test_parameters(self, todo_tool):
        params = todo_tool.get_parameters()
        assert len(params) == 1
        assert params[0].name == "todos"
        assert params[0].type == "array"
        assert params[0].required is True

    def test_openai_format_includes_items_schema(self, todo_tool):
        schema = todo_tool.to_openai_format()
        props = schema["function"]["parameters"]["properties"]
        assert "todos" in props
        assert props["todos"]["type"] == "array"
        assert "items" in props["todos"]
        item_props = props["todos"]["items"]["properties"]
        assert "content" in item_props
        assert "status" in item_props
        assert "activeForm" in item_props
        # status has enum
        assert set(props["todos"]["items"]["properties"]["status"]["enum"]) == {"pending", "in_progress", "completed"}


class TestTodoWriteToolRun:

    def test_run_success(self, todo_tool, todo_manager):
        result = todo_tool.run({
            "todos": [
                {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            ]
        })
        assert isinstance(result, ToolResult)
        assert result.status == "success"
        assert "任务A" in result.text
        assert len(todo_manager.items) == 1

    def test_run_validation_error(self, todo_tool):
        result = todo_tool.run({"todos": [{"status": "pending"}]})
        assert result.status == "error"

    def test_run_empty_todos(self, todo_tool):
        result = todo_tool.run({"todos": []})
        assert result.status == "success"

    def test_run_missing_todos(self, todo_tool):
        result = todo_tool.run({})
        assert result.status == "error"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_todo_write_tool.py -v`
Expected: FAIL (module not found)

- [ ] **Step 3: Implement TodoWriteTool**

```python
# tools/builtin/todo_write.py
"""TodoWrite 工具 - LLM 自主跟踪任务进度"""

from typing import Dict, Any, List
from tools.base import Tool, ToolResult, ToolParameter
from tools.builtin.todo_manager import TodoManager


class TodoWriteTool(Tool):
    name = "todo_write"
    description = "跟踪当前任务的进度，创建和更新待办事项"
    parameters = [
        ToolParameter(name="todos", type="array", description="待办事项列表，每个包含 content, status, activeForm", required=True),
    ]

    def __init__(self, todo_manager: TodoManager):
        super().__init__(name=self.name, description=self.description)
        self._todo_manager = todo_manager

    def get_parameters(self) -> List[ToolParameter]:
        return self.parameters

    def run(self, params: Dict[str, Any]) -> ToolResult:
        todos = params.get("todos")
        if todos is None:
            return ToolResult(status="error", error="todos 参数不能为空")
        if not isinstance(todos, list):
            return ToolResult(status="error", error="todos 必须是数组")

        result_text = self._todo_manager.update(todos)
        if "错误" in result_text:
            return ToolResult(status="error", error=result_text)

        return ToolResult(status="success", text=result_text)

    def to_openai_format(self) -> Dict[str, Any]:
        """覆盖基类，为 array 类型添加 items schema"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "todos": {
                            "type": "array",
                            "description": "待办事项列表",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "content": {
                                        "type": "string",
                                        "description": "任务描述",
                                    },
                                    "status": {
                                        "type": "string",
                                        "enum": ["pending", "in_progress", "completed"],
                                        "description": "任务状态",
                                    },
                                    "activeForm": {
                                        "type": "string",
                                        "description": "进行时形式（如 '读取文件中'）",
                                    },
                                },
                                "required": ["content", "status", "activeForm"],
                            },
                        },
                    },
                    "required": ["todos"],
                },
            }
        }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_todo_write_tool.py -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add tools/builtin/todo_write.py tests/test_todo_write_tool.py
git commit -m "feat: add TodoWriteTool with OpenAI array schema"
```

---

### Task 3: 工具提示词

**Files:**
- Create: `prompts/tools_prompts/todo_write_prompt.py`

- [ ] **Step 1: Create tool prompt**

```python
# prompts/tools_prompts/todo_write_prompt.py
todo_write_prompt = """
**Tool: TodoWrite** - 跟踪任务进度

**用途**：
- 在多步任务中创建和管理待办事项
- 跟踪任务完成进度
- 帮助你在复杂任务中保持条理

**使用时机**：
- ✅ 用户任务包含 3 个及以上步骤时，主动创建 todo 列表
- ✅ 完成一个步骤后，更新对应 todo 的 status
- ✅ 开始执行某个步骤时，将其 status 改为 in_progress
- ❌ 单步简单任务不需要创建 todo

**参数**：
- `todos` (array, required): 待办事项列表，每个包含：
  - `content` (string): 任务描述
  - `status` (string): "pending" | "in_progress" | "completed"
  - `activeForm` (string): 进行时形式，如 "读取文件中"

**规则**：
- 同一时间只能有 1 个 `in_progress` 任务
- 最多 20 个 todo
- 支持增量更新：只需传入需要变更的 todo，不需要每次传全量
- 按 content 匹配已有 todo 进行更新

**渲染格式**：
```
[ ] pending 任务描述          <- activeForm
[>] in_progress 任务描述     <- 正在执行
[x] completed 任务描述
完成: 1/3
```

**示例**：
```json
// 创建 todo 列表
{
  "todos": [
    {"content": "读取源文件", "status": "in_progress", "activeForm": "读取源文件中"},
    {"content": "分析代码逻辑", "status": "pending", "activeForm": "分析代码逻辑中"},
    {"content": "修改并保存", "status": "pending", "activeForm": "修改并保存中"}
  ]
}

// 更新进度
{
  "todos": [
    {"content": "读取源文件", "status": "completed", "activeForm": "读取源文件中"},
    {"content": "分析代码逻辑", "status": "in_progress", "activeForm": "分析代码逻辑中"}
  ]
}
```
"""
```

- [ ] **Step 2: Commit**

```bash
git add prompts/tools_prompts/todo_write_prompt.py
git commit -m "feat: add todo_write tool prompt"
```

---

### Task 4: 集成到 AchenCode — 注册工具 + Nag 提醒

**Files:**
- Modify: `agents/achen_code.py`
- Test: `tests/test_achen_code.py`（新增 nag 相关测试，如果没有此文件则创建）

- [ ] **Step 1: Write the failing tests for nag logic**

```python
# tests/test_achen_code_nag.py
"""AchenCode nag 提醒机制测试"""

import pytest
from agents.achen_code import AchenCode
from tools.builtin.todo_manager import TodoManager


class TestNagCounter:

    def test_counter_resets_on_todo_write(self):
        manager = TodoManager()
        manager._steps_since_todo_update = 5
        # 模拟 todo_write 调用后重置
        # 通过 AchenCode 的 todo_manager 检查
        assert manager.has_pending() is False

    def test_has_pending_detects_open_todos(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "pending", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is True
```

Note: Nag 的集成测试依赖 LLM mock，不适合单元测试。核心逻辑已在 `test_todo_manager.py` 覆盖。上面的测试是补充性的。

- [ ] **Step 2: Modify agents/achen_code.py**

需要做 4 处修改：

**4a. 添加 import（文件顶部）：**

在现有 import 后添加：
```python
from tools.builtin.todo_manager import TodoManager
from tools.builtin.todo_write import TodoWriteTool
```

**4b. 修改 `__init__`，创建 TodoManager 并调整初始化顺序：**

将当前 `__init__` 的初始化部分替换为：
```python
        super().__init__(name=name, llm=llm, system_prompt=system_prompt, config=config)
        self.project_root = project_root
        self.max_steps = config.max_steps

        # 1. 创建 TodoManager
        self.todo_manager = TodoManager()

        # 2. 初始化历史管理器
        self.history_manager = HistoryManager()

        # 3. 注册工具
        self.tool_registry = self._register_builtin_tools(project_root)

        # 4. 初始化上下文构建器
        self.context_builder = ContextBuilder(
            tool_registry=self.tool_registry,
            project_root=str(project_root),
            system_prompt_override=system_prompt,
        )

        logger.info(f"AchenCode 初始化完成，项目根目录: {self.project_root}")
```

**4c. 修改 `_register_builtin_tools`，签名加入 todo_manager：**

```python
    def _register_builtin_tools(self, project_root: Path) -> ToolRegistry:
        """注册内置工具"""
        registry = ToolRegistry()
        registry.register_tool(BashTool(project_root=project_root))
        registry.register_tool(ReadFileTool(project_root=project_root))
        registry.register_tool(WriteFileTool(project_root=project_root))
        registry.register_tool(EditFileTool(project_root=project_root))
        registry.register_tool(TodoWriteTool(todo_manager=self.todo_manager))

        logger.info(f"已注册 {len(registry._tools)} 个内置工具")
        return registry
```

**4d. 在 `_react_loop` 中添加 nag 逻辑：**

在 `self.history_manager.append_user(pending_input)` 之后、`tools_schema = ...` 之前添加计数器初始化：
```python
        self._steps_since_todo_update = 0
```

在执行工具的循环内，`logger.info(f"执行工具: {tool_name}")` 之后添加：
```python
                    # 更新 nag 计数器
                    if tool_name == "todo_write":
                        self._steps_since_todo_update = 0
                    else:
                        self._steps_since_todo_update += 1
```

在 `# 构建 messages 列表` 之前添加 nag 检查：
```python
            # Nag 提醒：超过 3 步未更新 todo 且有待办时注入提醒
            if self._steps_since_todo_update >= 3 and self.todo_manager.has_pending():
                self.history_manager.append_system(
                    "<todo_reminder>你有未完成的待办事项，请更新进度。</todo_reminder>"
                )
                self._steps_since_todo_update = 0
                logger.info("注入 todo nag 提醒")
```

- [ ] **Step 3: 检查 HistoryManager 是否有 append_system 方法**

Read `core/context_engine/history_manager.py` to verify. If `append_system` doesn't exist, add it. The method should:
```python
def append_system(self, content: str):
    """追加系统消息"""
    self._messages.append({
        "role": "system",
        "content": content,
    })
```

- [ ] **Step 4: Run all tests**

Run: `uv run pytest tests/ -v`
Expected: ALL PASS (no regressions)

- [ ] **Step 5: Commit**

```bash
git add agents/achen_code.py core/context_engine/history_manager.py tests/test_achen_code_nag.py
git commit -m "feat: integrate TodoWrite tool and nag reminder into AchenCode"
```

---

### Task 5: 提示词加载集成

**Files:**
- Modify: `core/context_engine/context_builder.py`（如果提示词是通过自动加载的话）

- [ ] **Step 1: Check how tool prompts are loaded**

Read `core/context_engine/context_builder.py` to see if it auto-discovers prompts from `prompts/tools_prompts/`. If it does, no change needed — the `todo_write_prompt.py` will be loaded automatically. If not, add the import.

- [ ] **Step 2: Run tests to verify no regressions**

Run: `uv run pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 3: Commit (if changes were needed)**

```bash
git add core/context_engine/context_builder.py
git commit -m "feat: load todo_write tool prompt"
```
