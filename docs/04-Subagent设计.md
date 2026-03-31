# Subagent 设计

> 对应 learn-claude-code S04。将复杂任务委托给隔离的子代理执行。

---

## 核心思想

大任务拆解为子任务，每个子任务由独立 subagent 执行。Subagent 拥有干净的上下文（不继承主 agent 的对话历史），只返回最终文本结果。

**Context Isolation = Clean Reasoning**

---

## 委托流程

```
主 Agent
  ↓ 调用 task 工具
  ↓ 参数: { description, prompt, subagent_type }
  ↓
SubagentRunner
  ↓ 1. 加载对应类型的 system prompt
  ↓ 2. 创建过滤后的 ToolRegistry（统一 allow list）
  ↓ 3. 新建空的 messages[]
  ↓ 4. 运行独立的 ReAct 循环（max 30 步）
  ↓ 5. 返回最终文本
  ↓
主 Agent（收到结果，继续自己的循环）
```

---

## Subagent 类型

所有类型使用**统一的工具集**，通过系统提示词区分角色定位：

| 类型 | 角色定位 |
|------|----------|
| `general` | 通用编程任务 |
| `explore` | 搜索代码库、发现文件 |
| `summary` | 压缩长输出、生成摘要 |
| `plan` | 分析代码、生成实现方案 |

---

## 统一工具集

```python
SUBAGENT_TOOLS = {
    "list_files", "glob", "grep",
    "read_file", "bash",
}
```

| 可用工具 | 用途 |
|----------|------|
| `list_files` | 目录浏览 |
| `glob` | 文件名搜索 |
| `grep` | 文件内容搜索 |
| `read_file` | 读取文件 |
| `bash` | 执行命令 |

| 禁用工具 | 原因 |
|----------|------|
| `write_file` / `edit_file` | subagent 只读，不修改文件 |
| `task` | 禁止递归委托 |
| `todo_write` | 进度跟踪只在主 agent 层面 |
| `load_skill` | subagent 不需要 skill |

---

## 工具参数

```json
{
    "description": "搜索项目中的认证相关代码",
    "prompt": "找出所有与用户认证相关的文件，列出文件路径和关键函数名",
    "subagent_type": "explore"
}
```

- `description`（必填）：简短描述，用于日志
- `prompt`（必填）：完整的任务指令，subagent 的唯一输入
- `subagent_type`（必填）：agent 类型

---

## SubagentRunner 实现

```python
class SubagentRunner:
    def __init__(self, llm, tool_registry, system_prompt, project_root, max_steps=30):
        self.llm = llm
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.max_steps = max_steps

    def run(self, task_prompt_text: str) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task_prompt_text},
        ]

        for step in range(self.max_steps):
            response = self.llm.invoke_raw(messages, tools=self.tool_registry.get_openai_tools())
            message = response.choices[0].message
            tool_calls = message.tool_calls or []

            if not tool_calls:
                return message.content or ""

            messages.append({
                "role": "assistant",
                "content": response_text,
                "tool_calls": [tc.model_dump() for tc in tool_calls],
            })

            for call in tool_calls:
                observation = self._execute_tool(call.function.name, json.loads(call.function.arguments))
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": observation,
                })

        return "subagent 达到最大步数"
```

关键设计：
- Subagent 直接操作 `messages: list[dict]`，不经过 HistoryManager，保持简单
- 工具执行复用主 agent 的 `ToolRegistry` 中的工具实例（同进程）
- 上下文完全隔离：subagent 看不到主 agent 的任何历史

---

## 工具访问控制

```python
# tools/builtin/task.py
SUBAGENT_TOOLS = {"list_files", "glob", "grep", "read_file", "bash"}

def _create_filtered_registry(self, subagent_type: str) -> ToolRegistry:
    filtered = ToolRegistry()
    for tool_name in SUBAGENT_TOOLS:
        tool = self._parent_registry.get_tool(tool_name)
        if tool is not None:
            filtered.register_tool(tool)
    return filtered
```

通过白名单过滤，不在列表中的工具对 subagent 不可见。LLM 的 tools schema 只包含被允许的工具，模型自然不会调用它们。`subagent_type` 参数保留用于选择不同的系统提示词，但不影响工具集。

---

## 与主 Agent 的关系

```
AchenCode (主 Agent)
  ├── ToolRegistry (10 个工具: bash, read, write, edit, list_files, glob, grep, todo_write, load_skill, task)
  ├── HistoryManager (主对话历史)
  ├── ContextBuilder (完整上下文组装)
  └── _react_loop() (max 50 步)
        │
        └── task.run() 触发
              │
              └── SubagentRunner
                    ├── ToolRegistry (5 个工具: list_files, glob, grep, read_file, bash)
                    ├── messages[] (空，独立)
                    └── 独立 ReAct 循环 (max 30 步)
                          │
                          └── 返回最终文本 → 作为 tool 结果回到主循环
```

---

## 使用时机

- **使用**：复杂任务需要独立上下文（搜索、规划、子模块实现）
- **不使用**：简单单步操作、已知文件路径的直接操作
- **explore**：不知道具体文件在哪，需要搜索
- **plan**：需要先分析再制定方案
- **summary**：处理大量内容需要压缩
- **general**：需要执行命令的具体任务（但不能写文件）
