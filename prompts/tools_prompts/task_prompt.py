task_prompt = """**Tool: task** - 委派子任务给独立 subagent

启动一个独立上下文的 subagent 处理复杂的多步骤任务。

**使用时机**：
- 任务复杂、多步骤，需要专注执行时
- 需要隔离上下文避免父 agent 历史过长时
- 需要探索、摘要或规划时

**Subagent 类型**：
- `general`: 通用编程任务
- `explore`: 搜索代码库，定位相关文件
- `summary`: 压缩长输出或多文件发现
- `plan`: 生成实现步骤、依赖关系、风险评估

**参数**：
- `description` (string, required): 任务简短摘要（日志用）
- `prompt` (string, required): 完整的任务指令（subagent 看到的内容）
- `subagent_type` (string, required): general | explore | summary | plan

**不使用 task 的时机**：
- 已知确切文件路径时，直接用 read_file
- 简单单步任务，主 agent 可直接完成

**规则**：
- subagent 拥有干净的上下文（不继承父 agent 对话历史）
- subagent 共享文件系统（可访问同样文件）
- subagent 最多执行 30 步
- subagent 不能使用 task 工具（禁止递归）
- subagent 不能使用 write_file、edit_file、bash（只读模式，无 shell 权限）
- subagent 可用工具：list_files、glob、grep、read_file、todo_write

**示例**：
```json
{"description": "分析认证流程", "prompt": "查找认证相关文件，总结认证流程。返回文件路径和用途。", "subagent_type": "explore"}
```
```json
{"description": "添加测试函数", "prompt": "在 tests/test_main.py 中添加 test_hello 函数", "subagent_type": "general"}
```
"""
