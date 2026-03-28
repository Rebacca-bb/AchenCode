edit_file_prompt = """
**Tool: Edit File** - 精确替换文件中的文本

**用途**：
- 修改现有文件的部分内容
- 替换函数、变量、配置项
- 精准的定向编辑

**使用场景**：
- ✅ 修改函数实现
- ✅ 更新配置值
- ✅ 修复 bug（替换错误代码）
- ✅ 重命名变量/函数
- ❌ 创建新文件：使用 Write File 工具
- ❌ 完全覆盖文件：使用 Write File 工具

**参数**：
- `path` (string, required): 文件路径（相对或绝对）
- `old_text` (string, required): 要查找的精确文本（必须完全匹配，非正则）
- `new_text` (string, required): 替换后的文本

**行为说明**：
- 精确字符串匹配，不是正则表达式
- **只替换第一次出现**（安全机制，防止误改）
- 如果 `old_text` 在文件中多次出现，会告诉你匹配了几处但只改了第一处
- 使用 UTF-8 编码

**响应格式**：
```json
{
  "status": "success | error",
  "text": "已编辑: main.py（第 1/3 处匹配，+2 行）"
}
```

**示例**：
```json
// 替换函数实现
{
  "path": "main.py",
  "old_text": "def hello():\\n    print('hi')",
  "new_text": "def hello():\\n    print('Hello World')"
}

// 更新配置值
{
  "path": "config.json",
  "old_text": "\\"port\\": 3000",
  "new_text": "\\"port\\": 8080"
}

// 删除一行（new_text 为空字符串）
{
  "path": "main.py",
  "old_text": "import unused_module\\n",
  "new_text": ""
}
```

**注意事项**：
- ⚠️ `old_text` 必须精确匹配（包括空格、缩进、换行）
- ⚠️ 只替换第一次匹配，多处相同文本需要多次调用
- ⚠️ 建议先用 Read File 查看文件内容，确认 `old_text` 的精确文本
"""
