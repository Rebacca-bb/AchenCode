glob_prompt = """
工具名称: glob
工具描述: 使用 glob 模式搜索文件名（安全、可控、可复现）。返回匹配的文件路径列表。

使用方式
- 使用 glob 按文件名或模式查找文件（非文件内容）。
- pattern 是 glob 语法，不是正则：`*.py` 当前目录、`**/*.py` 递归搜索。
- 不要用 bash find 命令搜索文件，使用此工具可自动忽略无关目录。

参数（JSON 对象）
- pattern (string, 必填)
  Glob 模式，例如 '**/*.py'、'src/**/*.ts'。
- path (string, 可选, 默认 ".")
  搜索起始目录（相对于项目根目录）。
- limit (integer, 可选, 默认 50)
  最大返回结果数（1-200）。
- include_hidden (boolean, 可选, 默认 false)
  是否包含隐藏文件和目录。
- include_ignored (boolean, 可选, 默认 false)
  是否遍历忽略的目录（node_modules, dist 等）。

规则
- 路径限制在项目根目录内（沙箱安全）。
- 自动忽略 node_modules、__pycache__、.git 等常见目录。
- 内置熔断：扫描超过 20000 条目或超过 2 秒自动停止。
- 结果过多时自动截断。

示例
1) 搜索所有 Python 文件

{"pattern": "**/*.py"}

2) 搜索特定目录下的文件

{"pattern": "src/**/*.ts", "path": "src"}
"""
