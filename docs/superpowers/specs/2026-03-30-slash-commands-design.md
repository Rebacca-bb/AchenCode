# Slash 命令系统设计

## 概述

为 AchenCode 添加 slash 命令系统，支持在 CLI 交互模式下通过 `/` 前缀命令执行常用操作。采用注册表模式，每个命令一个函数，方便扩展。

## 命令列表

| 命令 | 参数 | 行为 | 依赖 |
|------|------|------|------|
| `/help` | 无 | 打印所有命令名 + 描述 | `get_all()` |
| `/status` | 无 | 打印 provider/model、session_id、token 估算、消息数 | `config`, `history_manager` |
| `/skills` | 无 | 列出所有可用技能名 + 描述 | `skill_loader` |
| `/compact` | 无 | 手动触发上下文压缩，打印结果 | `agent.manual_compact()` |
| `/rollback` | 无 | 显示当前段 transcript 消息，选择行号回退 | transcript 文件, `history_manager` |
| `/clear` | 无 | 清空 HistoryManager，在 transcript 追加 `[clear]` 标记 | `history_manager` |
| `/quit` | 无 | 退出 REPL | 无 |

## 架构

### SlashContext

命令的运行上下文，包含命令执行所需的全部依赖：

```python
class SlashContext(NamedTuple):
    agent: AchenCode
    config: Config
    session_id: str
    transcript_path: Path
```

### 注册表

`cli/slash_commands.py` 提供三个函数：

- `register(name, handler, description)` — 注册命令
- `dispatch(input, context) -> bool` — 分派命令，返回 True 表示已处理
- `get_all() -> List[SlashEntry]` — 获取所有已注册命令

每个命令是一个 `SlashHandler` 函数，签名 `(context: SlashContext) -> None`。

### main.py 集成

REPL 循环中，用户输入先经过 `dispatch()`，返回 True 则跳过 `agent.run()`：

```python
while True:
    user_input = session.prompt(">>> ")
    if dispatch(user_input, context):
        continue
    result = agent.run(user_input)
```

## 文件结构

```
cli/
  __init__.py
  slash_commands.py          # 注册表（SlashContext, SlashEntry, register, dispatch, get_all）
  commands/
    __init__.py
    help_cmd.py
    status_cmd.py
    skills_cmd.py
    compact_cmd.py
    rollback_cmd.py
    clear_cmd.py
    quit_cmd.py
```

## 各命令详细设计

### /help

调用 `get_all()` 获取所有命令，格式化输出命令名和描述。

### /status

从 `context.config` 和 `context.agent.history_manager` 读取信息，打印：
- LLM: `{provider}/{model}`
- Session: `{session_id}`
- Messages: `{len(history_manager)}`
- Tokens: `~{estimate_tokens()}`

### /skills

调用 `context.agent.skill_loader.get_all_skills()` 获取技能列表，打印技能名和描述。

### /compact

调用 `context.agent.manual_compact()` 触发压缩。需要在 `AchenCode` 上新增公开方法：

```python
def manual_compact(self) -> bool:
    """手动触发上下文压缩"""
    history_dicts = self.history_manager.to_messages()
    summary = self.summary_compressor.compress(history_dicts)
    if summary:
        self.history_manager.auto_compact(summary=summary)
        return True
    return False
```

成功打印"压缩完成"，失败打印"压缩失败"。

### /rollback

**规则**：
1. 读取当前 session 的 `messages.jsonl`
2. 找到最后一个 `[clear]` 标记的位置
3. 显示该标记之后的所有消息（时间戳 + 角色 + 内容摘要）
4. 用户输入行号，重建 HistoryManager 到该位置
5. 如果没有 `[clear]` 标记，显示全部消息

**消息显示格式**：
```
  1. [user]       10:30:15  帮我查看项目结构
  2. [assistant]  10:30:18  好的，我来查看...
  3. [tool]       10:30:20  bash: ls -la ...
  ...
```

**重建逻辑**：
1. `history_manager.clear()`
2. 从 JSONL 按顺序读取到选中的行
3. 根据每行的 `role` 调用 `append_user` / `append_assistant` / `append_tool`
4. 注意：rebuild 时不触发 `on_append`（避免重复写入 transcript）

需要 `HistoryManager` 新增一个方法来支持不带 `on_append` 的重建，或者在 rebuild 时临时关闭回调。设计上可以通过 `HistoryManager.clear()` 的参数控制：

```python
def clear(self, fire_on_append: bool = True) -> None:
    self._messages.clear()
    if fire_on_append:
        self._on_append = on_append  # 保留原回调
```

更简单的做法：新增 `rebuild(messages)` 方法，批量设置消息列表且不触发回调。

### /clear

1. 在 transcript 中追加一条 `[clear]` 标记消息
2. 调用 `context.agent.history_manager.clear()` 清空内存
3. 打印"会话已清空"

标记格式：JSONL 中写入 `{"role": "system", "content": "[clear]", "timestamp": "..."}`

### /quit

调用 `sys.exit(0)` 或设置循环退出标志。

## 后端改动

唯一需要改动的后端文件是 `agents/achen_code.py`，新增 `manual_compact()` 方法（3 行代码）。其他所有后端逻辑不变。

`HistoryManager` 可能需要新增 `rebuild()` 方法来支持 `/rollback`，但这取决于实现方式——如果 rebuild 时可以临时禁用 `on_append`，也可以不改 HistoryManager。
