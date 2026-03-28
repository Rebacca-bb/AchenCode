# TaskTool 设计文档

## 目标

在 AchenCode 中添加 TaskTool，让 LLM 可以将复杂任务拆分为子任务，委派给独立的 subagent 执行。参考 MyCodeAgent 的 `tools/builtin/task.py` 实现。

## 方案

**TaskTool + SubagentRunner**。TaskTool 是入口（Tool 子类），根据 `subagent_type` 选择不同的系统提示词和工具集。SubagentRunner 直接构建 messages[]，不依赖 ContextBuilder，实现完全的上下文隔离。

## 核心概念

- **上下文隔离**：subagent 有全新的 messages[]，不继承父 agent 的对话历史，不加载 ContextBuilder 的 tool prompts
- **四种 agent 类型**：general（全量工具）、explore（只读）、summary（只读）、plan（只读）
- **工具过滤：allow list**：每种类型只能访问允许的工具，而不是从父工具集中排除
- **摘要返回**：subagent 只返回最终文本摘要，整个上下文丢弃
- **禁止递归**：subagent 工具集不包含 task，防止无限委派
- **共享 LLM**：subagent 和父 agent 共享同一个 LLM 客户端
- **共享文件系统**：subagent 和父 agent 共享 project_root

## 数据模型

### TaskTool 参数

```python
{
    "description": str,     # 任务简短摘要（日志用）
    "prompt": str,         # 完整任务指令
    "subagent_type": str,  # "general" | "explore" | "summary" | "plan"
}
```

## 模块设计

### SubagentRunner 类

文件：`tools/builtin/task.py`

SubagentRunner 是内部类，负责运行 subagent 的 ReAct 循环：

```python
class SubagentRunner:
    def __init__(self, llm, tool_registry, system_prompt, project_root, max_steps=30):
        self.llm = llm
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.project_root = project_root
        self.max_steps = max_steps
        self.messages = []

    def run(self, task_prompt: str) -> str:
        self.messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task_prompt}
        ]
        # ReAct 循环...
```

**关键点**：
- 直接构建 messages[]，不用 ContextBuilder
- 系统提示词由 TaskTool 根据类型组合，不从文件自动加载
- 共享同一个 LLM 客户端
- 最大 30 步安全限制

### TaskTool 类

文件：`tools/builtin/task.py`（和 SubagentRunner 在同一文件）

```python
class TaskTool(Tool):
    name = "task"
    description = task_prompt  # 从 prompts/tools_prompts/task_prompt.py 导入

    parameters = [
        ToolParameter(name="description", type="string",
                      description="任务简短摘要", required=True),
        ToolParameter(name="prompt", type="string",
                      description="完整任务指令", required=True),
        ToolParameter(name="subagent_type", type="string",
                      description="general | explore | summary | plan", required=True),
    ]

    def __init__(self, project_root, llm, parent_registry):
        super().__init__(name=self.name, description=self.description, project_root=project_root)
        self._llm = llm
        self._parent_registry = parent_registry
```

### 四种 Agent 类型

| 类型 | 工具集 | 用途 |
|------|--------|------|
| `general` | bash, read_file, write_file, edit_file | 通用编程任务 |
| `explore` | bash, read_file | 代码探索、文件搜索分析 |
| `summary` | bash, read_file | 内容摘要、总结 |
| `plan` | bash, read_file | 规划实现方案 |

```python
TOOL_ACCESS = {
    "general": {"bash", "read_file", "write_file", "edit_file"},
    "explore": {"bash", "read_file"},
    "summary": {"bash", "read_file"},
    "plan":    {"bash", "read_file"},
}

VALID_SUBAGENT_TYPES = {"general", "explore", "summary", "plan"}
```

### 系统提示词

每种类型对应一个 agent prompt 文件（在 `prompts/agents_prompts/` 中）：

- `subagent_general_prompt.py` — 通用编程 subagent，可用全部工具
- `subagent_explore_prompt.py` — 只读探索，不能修改文件
- `subagent_summary_prompt.py` — 摘要，只读
- `subagent_plan_prompt.py` — 规划，只读

TaskTool 在 `run()` 中组合系统提示词：

```python
role_prompt = _get_subagent_prompt(subagent_type)
system_prompt = f"{role_prompt}\n\n# Task\n{description}"
```

### 提示词文件

- `prompts/tools_prompts/task_prompt.py` — TaskTool 的工具描述（给父 agent 看的）
- `prompts/agents_prompts/subagent_general_prompt.py` — general subagent 系统提示词
- `prompts/agents_prompts/subagent_explore_prompt.py` — explore subagent 系统提示词
- `prompts/agents_prompts/subagent_summary_prompt.py` — summary subagent 系统提示词
- `prompts/agents_prompts/subagent_plan_prompt.py` — plan subagent 系统提示词

### 注册

在 `agents/achen_code.py` 中：
- `from tools.builtin.task import TaskTool` 替换 `from tools.builtin.subagent import SubagentTool`
- `SubagentTool(...)` 替换为 `TaskTool(...)`
- `EXCLUDED_TOOLS` 相关的 nag 计数器中 `"subagent"` 改为 `"task"`

## 涉及文件

| 文件 | 变更 |
|------|------|
| `tools/builtin/task.py` | 新建，TaskTool + SubagentRunner（替换 subagent.py） |
| `tools/builtin/subagent.py` | 删除 |
| `prompts/tools_prompts/task_prompt.py` | 新建，TaskTool 工具描述 |
| `prompts/tools_prompts/subagent_prompt.py` | 删除（不再需要，每个类型有自己的 agent prompt） |
| `prompts/agents_prompts/subagent_general_prompt.py` | 新建 |
| `prompts/agents_prompts/subagent_explore_prompt.py` | 新建 |
| `prompts/agents_prompts/subagent_summary_prompt.py` | 新建 |
| `prompts/agents_prompts/subagent_plan_prompt.py` | 新建 |
| `agents/achen_code.py` | 修改：注册 TaskTool 替换 SubagentTool |
| `tests/test_subagent_tool.py` | 重写为 test_task_tool.py |
| `docs/2026-03-28-subagent-design.md` | 更新本文档 |

## 不做的事

- 不用 ContextBuilder（subagent 直接构建 messages[]）
- 不支持 model 选择（AchenCode 只有一个 LLM）
- 不支持 mode（只有 oneshot）
- 不支持 persistent/parallel（没有 TeamManager）
- 不让 subagent 使用 todo_write 工具
- 不让 subagent 使用 task 工具（禁止递归）
