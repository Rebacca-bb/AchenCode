# Subagent 设计文档

## 目标

在 AchenCode 中添加 Subagent 工具，让 LLM 可以将复杂任务拆分为子任务，委派给独立的 subagent 执行。参考 learn-claude-code 的 s04 实现。

## 方案

**SubagentTool + 内部轻量 runner**。SubagentTool 是 Tool 子类，内部创建独立的 HistoryManager、ContextBuilder、ToolRegistry，运行自己的 ReAct 循环。复用现有架构，不重复代码。

## 核心概念

- **上下文隔离**：subagent 有全新的 messages[]，不继承父 agent 的对话历史
- **工具筛选**：subagent 的工具集 = 父 agent 工具集减去 todo_write 和 subagent
- **摘要返回**：subagent 只返回最终文本摘要，整个上下文丢弃
- **禁止递归**：subagent 不能再派生 subagent，防止无限委派
- **共享 LLM**：subagent 和父 agent 共享同一个 LLM 客户端
- **共享文件系统**：subagent 和父 agent 共享 project_root

## 数据模型

### SubagentTool 参数

```python
{
    "task": str  # 要委派给 subagent 的任务描述
}
```

## 模块设计

### SubagentTool 类

文件：`tools/builtin/subagent.py`

```python
class SubagentTool(Tool):
    name = "subagent"
    description = "将子任务委派给独立的 subagent，拥有干净的上下文"

    parameters = [
        ToolParameter(name="task", type="string",
                      description="要委派给 subagent 的任务描述", required=True),
    ]

    def __init__(self, project_root: Path, llm: HelloAgentsLLM, parent_registry: ToolRegistry):
        # 从父 registry 筛选工具（排除 todo_write 和 subagent）
        ...
```

**排除的工具**：
- `todo_write`：进度跟踪只在主 agent 层面有意义
- `subagent`：防止递归委派

### 子 Agent 的创建与执行

SubagentTool 内部创建轻量 runner，不创建完整的 AchenCode 实例：

```python
def _run_subagent(self, task: str) -> str:
    # 1. 独立的 history + context_builder
    history = HistoryManager()
    context_builder = ContextBuilder(
        tool_registry=self._child_registry,
        project_root=str(self._project_root),
        system_prompt_override=SUBAGENT_SYSTEM_PROMPT,
    )

    # 2. 独立的 ReAct 循环（最多 30 步）
    history.append_user(task)
    tools_schema = self._child_registry.get_openai_tools()

    for step in range(30):
        messages = context_builder.build_messages(history.to_messages())
        raw_response = self._llm.invoke_raw(messages, tools=tools_schema, tool_choice="auto")
        response_text = self._extract_content(raw_response) or ""
        tool_calls = self._extract_tool_calls(raw_response)

        if tool_calls:
            history.append_assistant(content=str(response_text), tool_calls=tool_calls)
            for call in tool_calls:
                # 执行工具，追加结果到 history
                ...
        else:
            return response_text

    return "subagent 达到最大步数"
```

**关键点**：
- 直接在 SubagentTool 内写循环，不创建 AchenCode 实例
- 共享同一个 LLM 客户端（不新建连接）
- 共享 project_root
- 工具实例共享（BashTool/ReadFileTool 等无状态工具）
- 最大 30 步安全限制

### 子 Agent 系统提示词

```python
SUBAGENT_SYSTEM_PROMPT = """你是一个编程 subagent。完成给定的任务，然后返回简洁的摘要。

工作原则：
1. 专注完成你的任务，不要做额外的事
2. 完成后用 1-3 句话总结你做了什么
3. 如果遇到错误，在摘要中说明
"""
```

### 注册

在 `agents/achen_code.py` 的 `_register_builtin_tools` 中追加 SubagentTool：

```python
registry.register_tool(SubagentTool(
    project_root=project_root,
    llm=self.llm,
    parent_registry=registry,
))
```

**注意**：SubagentTool 必须在所有其他工具注册之后再注册，这样 `parent_registry` 已经包含完整的工具列表。

### 工具筛选逻辑

```python
EXCLUDED_TOOLS = {"todo_write", "subagent"}

for tool_name, tool in parent_registry._tools.items():
    if tool_name not in EXCLUDED_TOOLS:
        self._child_registry.register_tool(tool)
```

工具实例共享（同一个 BashTool/ReadFileTool 实例），因为它们是无状态的。

## 涉及文件

| 文件 | 变更 |
|------|------|
| `tools/builtin/subagent.py` | 新建，SubagentTool 类 |
| `prompts/tools_prompts/subagent_prompt.py` | 新建，工具提示词 |
| `agents/achen_code.py` | 修改：注册 SubagentTool |
| `tests/test_subagent_tool.py` | 新建，SubagentTool 测试 |

## 不做的事

- 不支持多种 agent 类型（explore/code/plan）
- 不允许递归委派（subagent 不能再派 subagent）
- 不做文件持久化
- 不让 subagent 使用 todo_write 工具
- 不创建完整的 AchenCode 实例（用轻量 runner）
