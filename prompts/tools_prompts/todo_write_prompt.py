todo_write_prompt = """**Tool: TodoWrite** - 管理任务列表，跟踪多步任务进度

声明式覆盖：每次提交完整列表（不做增量更新）。

**参数**：
- `summary` (string, required): 任务总体概述
- `todos` (array, required, max 10): 完整任务列表（覆盖更新），每项：
  - `content` (string, required, max 60 chars): 任务描述
  - `status` (string, required): pending | in_progress | completed | cancelled

**规则**：
- 每次提交完整列表，不做增量更新
- 同一时间只能有 1 个 in_progress
- 最多 10 个 todo，每项最多 60 字符
- 已完成的任务自动持久化

**示例**：
```json
{"summary": "实现用户认证", "todos": [
  {"content": "设计认证流程", "status": "in_progress"},
  {"content": "创建登录接口", "status": "pending"},
  {"content": "添加 JWT 验证", "status": "pending"}
]}
```
"""
