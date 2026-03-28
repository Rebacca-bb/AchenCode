read_file_prompt = """
**Tool: Read File** - 读取文件内容

**用途**：
- 读取项目源代码
- 查看配置文件
- 检查文档内容

**使用场景**：
- ✅ 读取单个文件内容
- ✅ 查看源代码实现
- ✅ 检查配置文件
- ❌ 列出目录：使用 Bash 的 `ls` 命令
- ❌ 搜索内容：使用 Grep 工具

**参数**：
- `path` (string, required): 文件路径（相对或绝对）

**文件限制**：
- 最大文件大小：10MB
- 不允许读取敏感文件：.env, .key, .pem, .ssh/
- 自动检测编码错误

**响应格式**：
```json
{
  "status": "success | error",
  "text": "文件内容（UTF-8 文本）"
}
```

**示例**：
```json
// 读取 Python 文件
{"path": "src/main.py"}

// 读取配置文件
{"path": "package.json"}

// 读取文档
{"path": "README.md"}
```

**注意事项**：
- 二进制文件会返回编码错误
- 文件过大（>10MB）会拒绝读取
- 路径不存在时返回错误
"""
