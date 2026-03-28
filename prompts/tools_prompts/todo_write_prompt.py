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
