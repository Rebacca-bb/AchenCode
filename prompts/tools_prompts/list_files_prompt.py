list_files_prompt = """
工具名称: list_files
工具描述: 安全的目录浏览工具，支持分页与过滤。

使用方式
- 使用 list_files 查看目录内容（文件和子目录列表）。
- 不要用 bash ls 命令查看目录，使用此工具可自动忽略 node_modules 等。

参数（JSON 对象）
- path (string, 可选, 默认 ".")
  要列出的目录路径（相对于项目根目录或绝对路径）。
- offset (integer, 可选, 默认 0)
  分页起始索引（>=0）。
- limit (integer, 可选, 默认 100)
  返回的最大条目数（1-200）。
- include_hidden (boolean, 可选, 默认 false)
  是否包含隐藏文件（以 '.' 开头的文件）。
- ignore (array, 可选)
  要忽略的 glob 模式列表。

规则
- 路径限制在项目根目录内（沙箱安全）。
- 自动忽略 node_modules、__pycache__、.git 等常见目录。
- 目录排在文件前面，同类型按名称字母顺序排序。
- 结果过多时自动截断，提示使用 offset 翻页。
"""
