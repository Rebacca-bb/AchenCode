subagent_prompt = """
**Tool: Subagent** - 委派子任务给独立 agent

**用途**：
- 将复杂任务拆分为子任务，委派给独立的 subagent 执行
- subagent 拥有干净的上下文（不继承父 agent 的对话历史）
- subagent 共享文件系统（可以读写同样的文件）

**使用时机**：
- ✅ 任务可以分解为多个独立子任务时
- ✅ 需要隔离上下文以避免父 agent 历史过长时
- ❌ 简单任务不需要委派
- ❌ 子任务依赖父 agent 的对话上下文时

**参数**：
- `task` (string, required): 要委派给 subagent 的任务描述

**规则**：
- subagent 拥有自己的独立工具集（bash, read_file, write_file, edit_file）
- subagent 不使用 todo_write（进度跟踪只在主层面）
- subagent 不能再派生 subagent（禁止递归）
- subagent 最多执行 30 步
- subagent 完成后返回简洁摘要（1-3 句话）

**示例**：
```json
// 让 subagent 分析代码
{
  "task": "阅读 src/utils.py 文件，分析其中的工具函数，返回函数列表和每个函数的用途"
}

// 让 subagent 修改文件
{
  "task": "在 tests/test_main.py 中添加一个测试函数 test_hello，验证 main.py 的 hello() 函数返回 'Hello World'"
}
```
"""
