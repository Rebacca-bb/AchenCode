# Slash 命令系统设计

## 概述

为 AchenCode 添加 slash 命令系统，支持在 CLI 交互模式下通过 `/` 前缀命令执行常用操作。采用注册表模式，每个命令一个函数，方便扩展。

## 命令列表

| 命令 | 参数 | 行为 |
|------|------|------|
| `/help` | 无 | 打印所有命令名 + 描述 |
| `/status` | 无 | 打印 provider/model、session_id、token 估算、消息数 |
| `/skills` | 无 | 列出所有可用技能名 + 描述 |
| `/compact` | 无 | 手动触发上下文压缩，打印结果 |
| `/rollback` | 无 | 显示当前 session 消息，选择回退点，创建新 session |
| `/resume <id>` | 无 | 显示历史 session 列表，交互选择，加载继续对话 |
| `/clear` | 无 | 清空上下文，创建新 session |
| `/quit` | 无 | 退出 REPL |

## Session 生命周期

每个 session 对应一个 `memory/session/{id}/messages.jsonl` 文件。

```
启动程序 → 自动创建 session
/rollback → 创建新 session（携带部分历史）
/clear   → 创建新 session（空上下文）
/resume <id> → 切换到已有 session（追加写入）
/quit    → 结束
```

磁盘上的 session 文件始终保留，不会被修改或删除：

```
memory/session/
  20260330_120000_123456/messages.jsonl    ← 原始对话
  20260330_121500_234567/messages.jsonl    ← rollback 或 clear 后的新段
  20260330_123000_345678/messages.jsonl    ← 再次 rollback/clear/resume
```

每个 JSONL 文件是干净的、连续的对话记录，不需要任何标记。

## 架构

### SlashContext

命令的运行上下文，包含命令执行所需的全部依赖。`SlashContext` 需要支持 session 切换（`/rollback`、`/clear`、`/resume` 都会改变 session），因此使用可变对象：

```python
class SlashContext:
    agent: AchenCode
    config: Config
    session_id: str               # 可变，session 切换时更新
    transcript_writer: TranscriptWriter  # 可变，session 切换时替换
```

### 注册表

`cli/slash_commands.py` 提供三个函数：

- `register(name, handler, description)` — 注册命令
- `dispatch(input, context) -> bool` — 分派命令，返回 True 表示已处理
- `get_all() -> List[SlashEntry]` — 获取所有已注册命令

每个命令是一个 `SlashHandler` 函数，签名 `(context: SlashContext, args: str) -> None`。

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
    resume_cmd.py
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

**流程**：
1. 读取当前 session 的 `messages.jsonl` 全部内容
2. 显示消息列表（时间戳 + 角色 + 内容摘要），用户选择行号
3. 生成新 session ID
4. 创建新 TranscriptWriter
5. 用选中行之前的消息重建 HistoryManager
6. 更新 `context.session_id` 和 `context.transcript_writer`

**消息显示格式**：
```
  1. [user]       10:30:15  帮我查看项目结构
  2. [assistant]  10:30:18  好的，我来查看...
  3. [tool]       10:30:20  bash: ls -la ...
  ...
输入行号回退（0 取消）:
```

**重建逻辑**：
1. 从 JSONL 按顺序读取到选中的行，构建 Message 对象列表
2. 调用 `history_manager.rebuild(messages)` 批量设置且不触发 `on_append`

### /resume（无参数）

**流程**：
1. 扫描 `memory/session/` 下所有 session 目录
2. 读取每个 session 的 `messages.jsonl` 最后一条消息作为预览
3. 用 `prompt_toolkit` 显示交互式选择列表（上下箭头移动，回车确认）
4. 用户选择后，读取该 session 的全部内容，构建 Message 对象列表
5. 用 `history_manager.rebuild(messages)` 重建
6. 更新 `context.session_id`
7. 创建指向原 JSONL 文件的 TranscriptWriter（追加写入）
8. 更新 `context.transcript_writer` 和 `history_manager._on_append`

**显示格式**：
```
选择要恢复的 session:
> 20260330_120000_123456  (20条消息)  最后: 帮我查看项目结构
  20260330_121500_234567  (5条消息)   最后: 会话已清空
  20260330_123000_345678  (12条消息)  最后: 读取 core/config.py
```

如果只有一个 session 或没有历史 session，打印提示信息。

### /clear

**流程**：
1. 生成新 session ID
2. 创建新 TranscriptWriter
3. 调用 `history_manager.clear()` 清空内存
4. 更新 `context.session_id` 和 `context.transcript_writer`
5. 打印"会话已清空"

### /quit

设置退出标志，REPL 循环结束。

## 后端改动

| 文件 | 改动 |
|------|------|
| `agents/achen_code.py` | 新增 `manual_compact()` 方法 |
| `core/context_engine/history_manager.py` | 新增 `rebuild()` 方法 |

**`rebuild()` 设计**：
```python
def rebuild(self, messages: List[Message]) -> None:
    """批量重建消息列表（不触发 on_append，用于 /rollback 和 /resume）"""
    self._messages.clear()
    self._messages.extend(messages)
```

其他后端文件（`core/`、`tools/`、`session/`）不变。

## Session 切换的 TranscriptWriter 更新

`/rollback`、`/clear`、`/resume` 都会改变当前 session。main.py 需要支持 `SlashContext` 修改 `transcript_writer` 后，后续的 `on_append` 回调指向新的 writer。

实现方式：`HistoryManager._on_append` 是一个回调函数，指向 `transcript_writer.append`。session 切换时需要同时更新 `HistoryManager._on_append`。

因此 `AchenCode` 需要暴露一个方法来更新 on_append 回调：

```python
def set_on_append(self, callback: Optional[Callable]) -> None:
    """更新 HistoryManager 的 on_append 回调（session 切换时使用）"""
    self.history_manager._on_append = callback
```

或者在 `HistoryManager` 上直接暴露：

```python
def set_on_append(self, callback: Optional[Callable[[Message], None]]) -> None:
    """更新 on_append 回调"""
    self._on_append = callback
```

选择后者更简单——命令通过 `context.agent.history_manager.set_on_append(new_writer.append)` 更新。
