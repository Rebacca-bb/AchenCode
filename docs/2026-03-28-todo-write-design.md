# TodoWrite 设计文档

## 目标

在 AchenCode 中添加 TodoWrite 工具，让 LLM 在多步任务中主动跟踪自己的进度。参考 learn-claude-code 的 s03 实现。

## 方案

**独立 TodoManager + TodoWriteTool**，完全复用现有 Tool 架构。TodoWriteTool 注册到 ToolRegistry，LLM 通过 tool_call 调用。

## 数据模型

### TodoItem

```python
{
    "content": str,        # 任务描述
    "status": str,         # "pending" | "in_progress" | "completed"
    "activeForm": str      # 进行时形式，如 "读取文件中"
}
```

### 验证规则

- 最多 20 个 todo
- 同一时间只能有 1 个 `in_progress`
- `content`、`status`、`activeForm` 都必填
- `status` 只能是 `"pending"` / `"in_progress"` / `"completed"`
- 允许传入部分列表（增量更新）

### 渲染格式

```
[ ] pending 任务描述          <- activeForm
[>] in_progress 任务描述     <- 正在执行
[x] completed 任务描述
完成: 1/3
```

## 模块设计

### TodoManager 类

文件：`tools/builtin/todo_manager.py`

```python
class TodoManager:
    def __init__(self):
        self.items: list[dict] = []

    def update(self, items: list[dict]) -> str:
        """合并更新 todo 列表，返回渲染文本"""

    def render(self) -> str:
        """渲染当前 todo 列表为文本"""

    def _validate(self, items: list[dict]) -> list[str]:
        """验证规则，返回错误列表"""

    def _find_by_content(self, content: str) -> dict | None:
        """按 content 查找已有 todo（用于合并）"""

    def has_pending(self) -> bool:
        """是否存在未完成的 todo"""
```

### 合并策略

- 传入的每个 item，按 `content` 匹配已有 todo
- 匹配到 → 更新 status 和 activeForm
- 没匹配到 → 追加为新 item
- 已有但未传入的 → 保持不变（不删除）

LLM 可以每次只传需要变更的几条，不用传全量。

### TodoWriteTool 类

文件：`tools/builtin/todo_write.py`

```python
class TodoWriteTool(Tool):
    name = "todo_write"
    description = "跟踪当前任务的进度，创建和更新待办事项"

    parameters = [
        ToolParameter(
            name="todos",
            type="array",
            description="待办事项列表，每个包含 content, status, activeForm",
            required=True
        )
    ]
```

- TodoWriteTool 持有 TodoManager 的引用
- 由 AchenCode 在初始化时注入 TodoManager 实例
- agent loop 也通过同一个 TodoManager 检查状态（用于 nag 判断）

### 注册

在 `agents/achen_code.py` 的 `_register_builtin_tools` 中追加 `TodoWriteTool`。

初始化流程变更：

```python
def __init__(self, ...):
    # 1. 创建 TodoManager
    self.todo_manager = TodoManager()
    # 2. 历史管理器
    self.history_manager = HistoryManager()
    # 3. 注册工具（传入 todo_manager）
    self.tool_registry = self._register_builtin_tools(project_root)
    # 4. 上下文构建器
    ...
```

## Nag 提醒机制

在 `_react_loop` 中增加计数器：

```python
self._steps_since_todo_update = 0

# 在执行工具后：
if tool_name == "todo_write":
    self._steps_since_todo_update = 0
else:
    self._steps_since_todo_update += 1

# 在构建 messages 之前，检查是否需要注入 reminder：
if self._steps_since_todo_update >= 3 and self.todo_manager.has_pending():
    reminder = "<todo_reminder>你有未完成的待办事项，请更新进度。</todo_reminder>"
    # 注入到 messages 中
```

**规则**：
- 阈值：3 步未更新就提醒
- 条件：只有存在 `pending` 或 `in_progress` 的 todo 时才提醒
- 全部 completed 则不提醒

## 涉及文件

| 文件 | 变更 |
|------|------|
| `tools/builtin/todo_manager.py` | 新建，TodoManager 类 |
| `tools/builtin/todo_write.py` | 新建，TodoWriteTool 类 |
| `prompts/tools_prompts/todo_write_prompt.py` | 新建，工具提示词 |
| `agents/achen_code.py` | 修改：注入 TodoManager，注册工具，nag 逻辑 |
| `tests/test_todo_manager.py` | 新建，TodoManager 单元测试 |
| `tests/test_todo_write_tool.py` | 新建，TodoWriteTool 集成测试 |

## 不做的事

- 不用 rich 渲染（等功能完成后统一用 rich）
- 不做文件持久化（当前是单次交互，不需要跨会话）
- 不改 main.py
