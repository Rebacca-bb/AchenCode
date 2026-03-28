write_file_prompt = """
**Tool: Write File** - 写入或创建文件

**用途**：
- 创建新文件
- 修改现有文件
- 生成代码文件
- 写入配置文件

**使用场景**：
- ✅ 创建新的源代码文件
- ✅ 生成配置文件
- ✅ 写入文档
- ✅ 修改现有文件内容（完全覆盖）
- ⚠️ 编辑现有文件的部分内容：建议使用 Edit 工具（未来实现）

**参数**：
- `path` (string, required): 文件路径（相对或绝对）
- `content` (string, required): 文件内容

**行为说明**：
- 自动创建父目录（如：`src/utils/file.py` 会自动创建 `src/utils/`）
- 现有文件会被**完全覆盖**
- 使用 UTF-8 编码写入

**响应格式**：
```json
{
  "status": "success | error",
  "text": "操作结果说明"
}
```

**示例**：
```json
// 创建 Python 文件
{
  "path": "src/hello.py",
  "content": "print('Hello World')\\n"
}

// 写入配置文件
{
  "path": "config.json",
  "content": "{\\n  \\\"port\\\": 8080\\n}\\n"
}

// 创建目录结构
{
  "path": "src/utils/helper.py",
  "content": "# Helper module\\n"
}
```

**注意事项**：
- ⚠️ 会覆盖现有文件，无确认提示
- ⚠️ 不支持部分编辑（如需修改部分内容，应先读取再完整写入）
- 确保路径和内容格式正确
"""
