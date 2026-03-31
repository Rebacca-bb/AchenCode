grep_prompt = """
工具名称: grep
工具描述: 搜索文件内容（优先使用 ripgrep，缺失则回退到 Python 实现）。返回匹配的文件路径、行号和匹配内容。

使用方式
- 搜索文件内容时始终使用此工具。
- 不要用 bash grep/rg 命令，此工具自动沙箱限制在项目根目录内。
- pattern 是正则表达式，include 是 glob 模式（文件过滤）。
- 强烈建议指定 include 参数以缩小搜索范围。

参数（JSON 对象）
- pattern (string, 必填)
  正则表达式模式，例如 'class\\s+User'、'TODO|FIXME'。
- path (string, 可选, 默认 ".")
  搜索起始目录（相对于项目根目录）。
- include (string, 可选)
  文件过滤的 glob 模式，例如 '*.py'、'*.ts'。强烈建议指定以缩小搜索范围。
- case_sensitive (boolean, 可选, 默认 false)
  是否区分大小写。

规则
- 路径限制在项目根目录内（沙箱安全）。
- 自动忽略 node_modules、__pycache__、.git 等常见目录。
- 内置 2 秒超时保护。
- 最多返回 100 条匹配结果。
- 结果按文件修改时间降序排序。

示例
1) 搜索所有文件中的 TODO

{"pattern": "TODO|FIXME"}

2) 在 Python 文件中搜索类定义

{"pattern": "class\\s+\\w+", "include": "*.py"}
"""
