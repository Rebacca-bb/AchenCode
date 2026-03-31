# /init 命令与 CODE_LAW 注入设计

> 日期：2026-03-31
> 状态：approved

---

## 目标

实现 `/init` 斜杠命令，让 Agent 分析当前项目并生成 `CODE_LAW.md` 文件。
生成的 `CODE_LAW.md` 作为 L2 层自动注入上下文，位于系统提示词和对话历史之间。

---

## 决策记录

| 决策 | 选择 | 理由 |
|------|------|------|
| 文件名 | `CODE_LAW.md` | 与 Claude Code 的 CLAUDE.md 区分 |
| 生成方式 | 复用 ReAct 循环 | 实现简单，复用现有工具能力 |
| Session 加载 | 每次 build_messages 从磁盘读 | mtime 缓存，不占 history 空间 |
| 实现方案 | 方案 A：最小改动 | 仅改 3 个文件，完全复用现有框架 |

---

## 上下文分层

```
messages = [
    L1: system 消息（系统提示词 + 工具描述）
    L2: system 消息（CODE_LAW.md，如有）       ← 本次实现
    L3: 对话历史（user / assistant / tool 消息序列）
]
```

L2 的特性：
- 不存入 HistoryManager，不参与 micro-compact / auto-compact
- 不写入 session JSONL（transcript）
- 每次 `build_messages()` 调用时从磁盘读取（mtime 缓存避免重复 IO）
- 文件修改后立即生效（下一轮对话自动加载新内容）

---

## 改动清单

### 1. `main.py` — 新增 `/init` 斜杠命令

在现有 slash command `if/elif` 链中新增 `/init` 分支。

流程：
1. 检查 `{project_root}/CODE_LAW.md` 是否存在
2. 存在则提示用户确认是否重新生成，取消则跳过
3. 拼接增强输入：`CODE_LAW_GENERATION_PROMPT` + 指引 Agent 用工具探索项目并写入 `CODE_LAW.md`
4. 调用 `agent.run(enhanced_input)` 进入正常 ReAct 循环
5. 执行完成后检查文件是否生成，显示成功/失败结果

预计新增 ~20 行代码。

### 2. `core/context_engine/context_builder.py` — 实现 L2 注入

新增 `_load_code_law()` 方法：
- 查找 `{project_root}/CODE_LAW.md`
- mtime 缓存：首次读取缓存内容和 mtime，后续仅 mtime 变化时重新读取
- 文件不存在或读取失败返回空字符串

修改 `build_messages()`：在 L1 和 L3 之间插入 L2。

```python
# L2: 项目规则 (CODE_LAW.md)
code_law = self._load_code_law()
if code_law:
    messages.append({
        "role": "system",
        "content": f"# 项目规则 (CODE_LAW)\n{code_law}",
    })
```

ContextBuilder 构造函数新增两个缓存属性：
- `_cached_code_law: str = ""`
- `_cached_code_law_mtime: float = 0.0`

预计新增 ~30 行代码。

### 3. `prompts/agents_prompts/init_prompt.py` — 新建

CODE_LAW 生成提示词，指导 Agent：
1. 使用 `list_files`、`glob`、`grep`、`read_file` 探索项目结构
2. 识别项目类型、构建/测试命令、代码风格、提交规范
3. 生成 `CODE_LAW.md` 到项目根目录

内容参考 MyCodeAgent 的 `CODE_LAW_GENERATION_PROMPT`，中文适配。

### 4. `docs/02-上下文构建设计.md` — 更新

将 L2 从"预留"状态更新为"已实现"。

---

## 不做的事

- **不新建独立模块**：`/init` 逻辑量不足以独立成文件
- **不做 InitTool**：`/init` 是一次性设置命令，不应注册为每轮可见的工具
- **不存入 history**：CODE_LAW 是项目级配置，不是对话内容
- **不支持多文件名 fallback**：只认 `CODE_LAW.md`，不 fallback 到 `CLAUDE.md`
