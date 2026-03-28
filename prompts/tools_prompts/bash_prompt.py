bash_prompt = """
**Tool: Bash** - 执行 shell 命令（带安全检查）

**用途**：
- 执行构建、测试、运行命令
- 系统工具和脚本执行
- 项目内的文件操作

**使用场景**：
- ✅ 构建/测试命令：`npm test`, `pytest`, `make build`
- ✅ Git 操作：`git status`, `git log`, `git diff`
- ✅ 文件操作：`ls`, `cat`, `find`（优先使用专门的文件工具）
- ❌ 文件搜索：优先使用 Grep/Glob 工具
- ❌ 文件读取：优先使用 read_file 工具

**参数**：
- `command` (string, required): 要执行的 shell 命令
- `timeout` (integer, optional): 超时时间（秒），默认 120

**安全限制**：
- 🚫 交互式命令：vim, vi, nano, top, htop, ssh, tmux, screen
- 🚫 破坏性命令：dd, fdisk, mkfs, shutdown, reboot
- 🚫 权限提升：sudo, su, doas

**响应格式**：
```json
{
  "status": "success | error",
  "text": "命令输出内容"
}
```

**示例**：
```json
// 运行测试
{"command": "pytest tests/"}

// 查看文件列表
{"command": "ls -la"}

// Git 状态
{"command": "git status"}
```
"""
