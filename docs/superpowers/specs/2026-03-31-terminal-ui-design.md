# AchenCode 终端 UI 设计（v3 — MyCodeAgent 子类重写模式）

> 日期: 2026-03-31
> 状态: 已批准

## 概述

参考 MyCodeAgent 的 `chat_test_agent.py`，采用**子类重写**模式实现终端 UI。Agent 基类 `_react_loop` 加 `_console()` 输出点，main.py 创建子类重写为 Rich 渲染。Slash 命令直接写在 main.py 的 if/elif 分支里。

## 架构

```
main.py（UI 层 + 主循环）
├── Rich Console + Gruvbox Dark Theme
├── class RichAchenCode(AchenCode)
│    ├── _console(msg)      → Rich 渲染（解析前缀，调 render 函数）
│    └── _execute_tool()    → Rich spinner + 工具面板
├── while True:
│    ├── if startswith("/") → if/elif 处理各 slash 命令
│    └── else → agent.run()  ← 阻塞，内部 _console() 输出
```

## 设计决策

| 维度 | 选择 |
|------|------|
| UI 架构 | 子类重写（MyCodeAgent 模式） |
| Slash 命令 | 直接写在 main.py 的 if/elif 里 |
| 配色方案 | Gruvbox Dark |
| 工具结果展示 | 摘要优先 |
| 输入提示符 | `❯ ` |
| 回复展示 | Panel + Markdown |
| 状态栏 | 进度条（上下文百分比） |

## Agent 层改动

### AchenCode（agents/achen_code.py）

新增两个方法，不改已有逻辑：

```python
def _console(self, message: str) -> None:
    """可被子类重写的输出方法（默认空实现）"""
    pass
```

`_execute_tool` 保持原有签名和逻辑，只是让它可以被重写（已经是普通方法，无需改动）。

### _react_loop 输出点

在 `_react_loop` 的 4 个位置加 `self._console()` 调用：

| 位置 | 消息格式 | 说明 |
|------|---------|------|
| 步骤开始 | `"step:{step}:{max_steps}"` | 每步循环开始 |
| 工具成功 | `"tool:{tool_name}:{observation_json}"` | 工具执行后 |
| 工具失败 | `"error:{tool_name}:{error_msg}"` | 工具返回 error |
| 最终回复 | `"response:{text}"` | 无工具调用，返回结果 |

消息用冒号分隔前缀，子类通过 `msg.split(":", 1)` 解析类型。

## main.py 子类

```python
class RichAchenCode(AchenCode):
    """带 Rich UI 的 AchenCode 子类"""

    def __init__(self, *args, console=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._rich_console = console

    def _console(self, message: str) -> None:
        msg_type, _, content = message.partition(":")
        if msg_type == "step":
            step, max_steps = content.split(":")
            render_step_line(int(step), int(max_steps))
        elif msg_type == "tool":
            name, _, obs_json = content.partition(":")
            # 解析 observation JSON，提取摘要
            tool_input = ...  # 从上下文获取
            summary = format_summary(name, tool_input, obs_json)
            render_tool_panel(name, summary, duration)
        elif msg_type == "error":
            name, _, err_msg = content.partition(":")
            render_error_panel(name, err_msg)
        elif msg_type == "response":
            render_response_panel(content)
```

> 注意：tool 消息需要同时传递 tool_input 来格式化摘要。方案是在 _react_loop 的工具执行点改消息格式为 `"tool:{name}:{json.dumps(input)}:{observation}"`，或者用结构化方式（如 dict）而非字符串。具体实现时选择更合适的方式。

### 更优方案：_console 传结构化数据

不用字符串拼接，改用 tuple/dict：

```python
# AchenCode._react_loop 里：
self._console({"type": "step", "step": step, "max_steps": self.max_steps})
self._console({"type": "tool", "name": tool_name, "input": tool_input, "result": observation, "duration": ...})
self._console({"type": "error", "name": tool_name, "message": err_msg})
self._console({"type": "response", "text": response_text})
```

子类 _console 根据 `event["type"]` 分发渲染。base 类 `_console` 忽略参数。

## Slash 命令

删除 `cli/slash_commands.py` 注册表和 `cli/commands/` 目录。所有命令直接写在 main.py：

```python
if user_input.startswith("/"):
    cmd = user_input.strip().lower()
    if cmd in ("/quit", "/q"):
        console.print("\n👋 再见！\n")
        break
    elif cmd == "/help":
        render_help_table(...)
    elif cmd == "/status":
        render_status_panel(...)
    elif cmd == "/skills":
        render_skills_table(...)
    elif cmd == "/compact":
        ...
    elif cmd == "/clear":
        ...
    elif cmd == "/resume":
        ...
    else:
        console.print(f"未知命令: {user_input}")
    continue
```

## ui/ 模块

```
ui/
├── __init__.py
├── console.py     # Rich Console singleton + Gruvbox Dark theme
├── theme.py       # GRUVBOX_DARK Theme + TOOL_BORDER_COLORS + TOOL_ICONS
├── formatter.py   # 工具结果摘要提取（10 个 formatter）
└── components.py  # render_banner, render_step_line, render_tool_panel, render_response_panel, render_error_panel, render_status_bar, render_help_table, render_status_panel, render_skills_table, render_success, render_failure
```

## 文件变更清单

| 文件 | 操作 | 说明 |
|------|------|------|
| `agents/achen_code.py` | 修改 | 加 `_console()` 方法，`_react_loop` 加 4 个输出点 |
| `main.py` | 重写 | Rich UI + RichAchenCode 子类 + slash 命令 if/elif |
| `ui/__init__.py` | 新建 | 模块 init |
| `ui/console.py` | 新建 | Rich Console singleton |
| `ui/theme.py` | 新建 | Gruvbox Dark 主题 |
| `ui/formatter.py` | 新建 | 工具结果摘要提取 |
| `ui/components.py` | 新建 | 所有 render 函数 |
| `cli/slash_commands.py` | 删除 | 不再需要 |
| `cli/commands/` | 删除整个目录 | 不再需要 |
| `tests/test_ui_*.py` | 新建 | UI 组件测试 |
| `CLAUDE.md` | 修改 | 更新架构描述 |

## 不在范围内

- 流式输出（Level C）
- 工具调用折叠/展开
- 权限确认面板
- 上下文压缩可视化动画
