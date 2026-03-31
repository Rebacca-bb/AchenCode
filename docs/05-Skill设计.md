# Skill 设计

> 对应 learn-claude-code S05。两层技能加载——工具描述内注入元数据，按需加载完整内容。

---

## 核心思想

Agent 的系统提示词空间有限，但领域知识（PDF 处理、代码审查、agent 构建等）内容很多。全部塞进提示词会浪费 token 且噪音大。

解决方案：**两层加载**
- Layer 1（工具描述内）：在 `load_skill` 工具的描述中嵌入技能元数据列表（name + description），让 LLM 知道有哪些技能可用
- Layer 2（按需加载）：LLM 判断需要某领域知识时，调用 `load_skill` 工具，返回完整技能体

类比：工具描述里的技能列表是"函数声明"，`load_skill` 返回的是"函数定义"。

---

## Skill 文件格式

每个技能是一个目录，包含一个 `SKILL.md`：

```
skills/
├── pdf/SKILL.md
├── code-review/SKILL.md
└── agent-builder/
    ├── SKILL.md
    ├── references/          # 可选：附带的参考文件
    └── scripts/             # 可选：附带的脚本
```

SKILL.md 结构（YAML frontmatter + markdown body）：

```markdown
---
name: pdf
description: 处理 PDF 文件 - 提取文本、创建 PDF、合并文档
---

# PDF 处理技能

## 读取 PDF
[详细指导...]

## 创建 PDF
[详细指导...]
```

- `name`：技能唯一标识（用于 `load_skill` 调用）
- `description`：一句话描述（注入工具描述用）
- body：完整技能内容

---

## 模块设计

### SkillLoader (`core/skills/skill_loader.py`)

职责：扫描 `skills/` 目录，解析 SKILL.md，缓存技能数据。

```python
@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str

class SkillLoader:
    def __init__(self, skills_dir: Path):
        # 扫描 skills/*/**/SKILL.md，解析 frontmatter，缓存到 self._skills

    def get_skill_list_text(self) -> str:
        """Layer 1：返回 name + description 列表文本，用于替换工具描述占位符"""

    def load_skill_body(self, name: str, arguments: str = "") -> Optional[str]:
        """Layer 2：返回完整 body（<skill> XML 包裹），arguments 追加到末尾"""
```

**设计决策：**
- 不引入 pyyaml 依赖——frontmatter 只有 name/description 两个字段，简单字符串分割足够
- 不做 mtime 缓存失效——学习项目，启动时加载一次即可
- `Skill` 用 frozen dataclass——符合项目不可变数据偏好
- 不使用 `$ARGUMENTS` 占位符替换——实际上所有 skill 都不含此占位符，arguments 统一追加到 body 末尾

### SkillTool (`tools/builtin/skill.py`)

遵循现有 Tool 模式，工具名 `load_skill`：

```python
class SkillTool(Tool):
    name = "load_skill"

    # 参数
    name: str          # 必填，技能名称
    arguments: str     # 可选，追加到 body 末尾

    def run(self, params) -> ToolResult:
        # 调用 skill_loader.load_skill_body()
        # 找不到时返回 error + 可用技能列表
```

### 工具描述集成（Layer 1 注入方式）

技能列表嵌入在 `skill_prompt.py` 的 `{{available_skills}}` 占位符位置，而非单独追加到系统提示词末尾。这样技能的发现和加载都归属于同一个工具，语义更内聚。

**skill_prompt.py 中的占位符：**

```python
skill_prompt = """
工具名称: load_skill
...

可用技能
{{available_skills}}
"""
```

**ContextBuilder 替换占位符：**

```python
# core/context_engine/context_builder.py
def __init__(self, ..., skills_prompt: str = ""):
    self.skills_prompt = skills_prompt  # 纯字符串，不依赖 SkillLoader

def _load_tool_prompts(self) -> str:
    for name, value in data.items():
        if name.endswith("_prompt") and isinstance(value, str):
            prompt_value = value.strip()
            if "{{available_skills}}" in prompt_value:
                prompt_value = prompt_value.replace(
                    "{{available_skills}}", self.skills_prompt
                )
            prompts.append(prompt_value)
```

**解耦原则：** ContextBuilder 只接收 `skills_prompt: str`，不持有 `SkillLoader` 引用。由 `AchenCode` 在初始化时调用 `skill_loader.get_skill_list_text()` 生成字符串后传入。

### Agent 集成

```python
# agents/achen_code.py
def __init__(self, ...):
    self.skill_loader = SkillLoader(skills_dir=project_root / "skills")
    # 传入 _register_builtin_tools（SkillTool 需要 skill_loader）
    # 传入 ContextBuilder（只需要 skills_prompt 字符串）

    self.context_builder = ContextBuilder(
        ...,
        skills_prompt=self.skill_loader.get_skill_list_text(),
    )
```

---

## 系统消息最终结构

```
┌─ system message ──────────────────────────┐
│ 系统提示词主体（角色定义、工作原则等）         │
│                                           │
│ {tools} 替换后的内容：                       │
│   ├── 可用工具列表（10 个工具）               │
│   └── 工具详细说明：                         │
│         ├── bash_prompt                    │
│         ├── read_file_prompt               │
│         ├── write_file_prompt              │
│         ├── edit_file_prompt               │
│         ├── list_files_prompt             │
│         ├── glob_prompt                   │
│         ├── grep_prompt                   │
│         ├── task_prompt                   │
│         ├── todo_write_prompt             │
│         └── skill_prompt                   │
│               ├── 工具名称、使用方式、参数...   │
│               └── 可用技能：                 │
│                     - pdf: PDF处理          │
│                     - code-review: 代码审查  │
└───────────────────────────────────────────┘
```

技能列表作为 Skill 工具描述的一部分出现在系统消息中，与 MyCodeAgent 的做法一致。

---

## 完整流程

```
启动时：
  SkillLoader 扫描 skills/
    → 解析 SKILL.md frontmatter
    → 缓存 {name: Skill}

  AchenCode 初始化：
    skill_loader.get_skill_list_text()
      → "- pdf: ...\n- code-review: ..."
    传入 ContextBuilder(skills_prompt=...)

每次 LLM 调用前（ContextBuilder）：
  _load_tool_prompts() 加载 skill_prompt.py
    → 替换 {{available_skills}} 为技能列表
    → 技能列表嵌入在工具详细说明内部

LLM 决定需要某领域知识时：
  → 调用 load_skill("pdf", "审查 src/main.pdf")
  → SkillTool.run()
    → skill_loader.load_skill_body("pdf", "审查 src/main.pdf")
    → 返回 <skill name="pdf">\n...body...\n\nARGUMENTS: 审查 src/main.pdf\n</skill>
  → 作为 tool 消息追加到 history
  → LLM 读取技能内容，按指导完成任务
```

**arguments 处理策略：** arguments 始终追加到 body 末尾（`ARGUMENTS: xxx`），不做 `$ARGUMENTS` 占位符替换。这是因为实际 skill 几乎不含占位符，arguments 的本质是"为什么加载这个 skill 的上下文"，追加方式更通用可靠。

---

## 已复制的测试用 Skills

从 learn-claude-code 复制 3 个 skill 用于测试：
- `skills/pdf/` — PDF 文件处理
- `skills/code-review/` — 代码审查
- `skills/agent-builder/` — Agent 构建（含 references/ 和 scripts/ 子目录）
