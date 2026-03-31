skill_prompt = """
工具名称: load_skill
工具描述: 从本地 skills 目录加载技能（结构化指令文档）。

使用方式
- 当任务匹配某个已命名技能，或用户明确要求使用时，调用此工具。
- 仅在需要时加载技能，不要预加载所有技能。

参数（JSON 对象）
- name (string, 必填)
  技能标识符（例如 "code-review"）。
- arguments (string, 可选)
  传递给技能的参数，用于替换技能体中的 $ARGUMENTS 占位符。

可用技能
{{available_skills}}

示例
1) 加载技能

{"name": "code-review"}

2) 带参数加载

{"name": "code-review", "arguments": "src/main.py"}

返回格式
- 技能内容以 `<skill name="...">` XML 标签包裹返回
- 加载后按照技能中的指导完成任务
- 不要重复加载同一个技能
"""
