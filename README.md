# AchenCode

模块化 AI 编程代理 CLI 工具，基于 OpenAI 兼容 API 构建。

## ✨ 特性

- **模块化架构**：清晰的目录结构，各组件解耦
- **OpenAI 兼容**：支持智谱、DeepSeek、OpenAI 等多种 LLM 提供商
- **可扩展**：预留了上下文工程和多代理协作的扩展接口
- **工具系统**：基于注册表的工具管理，易于添加新工具

## 📁 项目结构

```
AchenCode/
├── .env                          # 环境配置
├── pyproject.toml               # 项目配置（uv）
├── achencode/                   # 主包
│   ├── __main__.py             # CLI 入口
│   ├── core/                   # 核心模块
│   │   ├── agent.py           # Agent 基类
│   │   ├── llm.py             # LLM 客户端
│   │   ├── config.py          # 配置管理
│   │   ├── env.py             # 环境加载
│   │   ├── exceptions.py      # 异常类
│   │   ├── context_engine/    # 上下文工程（预留）
│   │   └── team_engine/       # 多代理协作（预留）
│   ├── agents/                 # Agent 实现
│   │   └── react_agent.py     # ReAct 模式 Agent
│   ├── tools/                  # 工具系统
│   │   ├── base.py            # 工具基类
│   │   ├── registry.py        # 工具注册表
│   │   └── builtin/           # 内置工具
│   │       ├── bash.py        # Shell 命令
│   │       ├── read_file.py   # 读取文件
│   │       └── write_file.py  # 写入文件
│   ├── utils/                  # 工具函数
│   └── prompts/                # 提示词模板
└── tests/                      # 测试文件
```

## 🚀 快速开始

### 1. 安装依赖

使用 uv（推荐）：
```bash
uv sync
```

或使用 pip：
```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑 `.env` 文件：
```bash
LLM_PROVIDER=zhipu
LLM_API_KEY=your_api_key_here
LLM_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4/
LLM_MODEL_ID=glm-4.7
```

### 3. 运行

```bash
# 使用 uv
uv run achencode "你的任务描述"

# 或直接运行
python -m achencode "你的任务描述"
```

## 📝 使用示例

```bash
# 简单问答
uv run achencode "用中文回答：1+1等于几？"

# 文件操作（当前版本需要手动实现工具调用逻辑）
uv run achencode "帮我创建一个 README 文件"
```

## 🔧 当前功能

### ✅ 已实现

- [x] 模块化项目结构
- [x] LLM 客户端（OpenAI 兼容）
- [x] 配置管理（.env 支持）
- [x] 工具注册系统
- [x] 基础工具（bash, read_file, write_file）
- [x] ReAct Agent 框架
- [x] CLI 入口点

### 🚧 进行中

- [ ] 完整的工具调用逻辑（解析 LLM 的 tool_calls）
- [ ] ReAct 循环的完整实现
- [ ] 更多内置工具（edit_file, search_files 等）

### 🔮 未来计划

- [ ] Subagent 委托机制（s04 模式）
- [ ] 上下文压缩和摘要
- [ ] 多代理协作（Team Engine）
- [ ] 记忆分层管理
- [ ] MCP 服务器集成

## 🛠️ 开发

### 添加新工具

1. 在 `achencode/tools/builtin/` 创建新工具文件
2. 继承 `Tool` 基类
3. 实现 `run()` 方法
4. 在 `__main__.py` 中注册

示例：
```python
from achencode.tools.base import Tool, ToolResult, ToolParameter

class MyTool(Tool):
    name = "my_tool"
    description = "我的工具"
    parameters = [
        ToolParameter(name="input", type="string", description="输入", required=True)
    ]

    def run(self, params):
        input_value = params.get("input")
        # 处理逻辑
        return ToolResult(status="success", text="处理结果")
```

### 测试

```bash
# 运行测试（待实现）
uv run pytest
```

## 📄 许可证

MIT License

## 🙏 致谢

- [learn-claude-code](https://github.com/karpathy/learn-julia/tree/master/learn-claude-code) - Claude Code 学习项目
- [MyCodeAgent](https://github.com/helloagent-cn/MyCodeAgent) - HelloAgentsLLM 参考
