# TodoWrite 设计

> 对应 learn-claude-code S03。声明式任务列表，用于跟踪多步骤任务的进度。

---

## 核心思想

Agent 没有计划的循环会漂移。TodoWrite 让 Agent 在执行复杂任务前先列出步骤，逐步更新进度。

**声明式覆盖**：每次调用提交完整的 todo 列表，覆盖上一次的状态。不做增量更新。

---

## 数据模型

```python
class TodoItem:
    content: str       # 任务描述（最长 60 字符）
    status: str        # "pending" | "in_progress" | "completed" | "cancelled"

class TodoWriteTool(Tool):
    name = "todo_write"
    description = "管理任务列表，跟踪多步骤任务进度"
```

### 状态符号

| 状态 | 符号 | 含义 |
|------|------|------|
| pending | `[ ]` | 待执行 |
| in_progress | `[>]` | 执行中 |
| completed | `[x]` | 已完成 |
| cancelled | `[~]` | 已取消 |

---

## 参数

```json
{
    "summary": "实现用户登录功能",
    "todos": [
        {"content": "创建 User 模型", "status": "completed"},
        {"content": "编写登录接口", "status": "in_progress"},
        {"content": "添加表单验证", "status": "pending"}
    ]
}
```

- `summary`（必填）：当前任务的整体描述
- `todos`（必填）：完整列表，每次提交覆盖上次

---

## 校验规则

1. 最多 10 条 todo
2. 每条 content 最长 60 字符
3. 同一时刻只能有 1 条 `in_progress`
4. `summary` 不能为空

违反规则时返回 `status: "error"` + 具体提示。

---

## 输出格式

```
--- TODO ---
[x] 创建 User 模型
[>] 编写登录接口
[ ] 添加表单验证
-------------
[2/3]. In progress: 编写登录接口. Pending: 添加表单验证.
```

---

## Nag 提醒机制

Agent 容易在工具调用中忘记更新 todo。引入 nag 提醒：

```
在 ReAct 循环中：
  每执行一步（非 todo_write 调用），计数器 +1
  当计数器 >= 3 且有待办任务时：
    向 history 注入用户消息：
    "<todo_reminder>你有未完成的待办事项，请更新进度。</todo_reminder>"
    计数器重置
  执行 todo_write 时：计数器重置
```

---

## 持久化

当所有 todo 都完成（无 pending/in_progress）时，自动保存到 `memory/todos/` 目录。

文件名：`YYYY-MM-DD_HHMMSS_<summary前20字符>.md`

```markdown
# 实现用户登录功能

- [x] 创建 User 模型
- [x] 编写登录接口
- [x] 添加表单验证
```

---

## 使用时机

- **使用**：多步骤任务（>= 3 步），先规划再执行
- **不使用**：单步任务（读一个文件、执行一条命令）
- **主动创建**：Agent 收到复杂任务时主动创建 todo，不需要用户指示
- **即时更新**：完成一步立即更新状态，不要积攒
