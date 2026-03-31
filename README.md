# AchenCode: AI 编码代理 CLI 工具

![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg) ![License MIT](https://img.shields.io/badge/license-MIT-green.svg)

**AchenCode** 是一个基于 ReAct（Reason + Act）模式的智能编码代理 CLI 工具，能够通过与多个 LLM 提供商集成，实现自主的代码理解、分析和执行能力。适合学习 AI Agent 架构、LLM 工程和高级编程教学。

## ✨ 核心特性

### 🧠 ReAct 智能代理引擎
- **思考-行动-观察循环**：基于 ReAct 模式实现的完整推理链
- **多步骤推理**：支持长链推理，最多 50 步交互式任务分解
- **动态工具调用**：通过 OpenAI Function Calling 标准与 10+ 内置工具进行交互

### 🔗 多 LLM 提供商支持
- **广泛兼容性**：支持 OpenAI、Zhipu、DeepSeek、Qwen、Kimi、Ollama 等 10+ 提供商
- **智能自适应**：自动检测 API 密钥格式并应用提供商特定的兼容性处理
- **灵活配置**：主轻 LLM 二层架构，轻量级 LLM 用于 Subagent 任务委托

### 💾 智能上下文管理
- **双层压缩机制**：
  - **微压缩**：非破坏性视图，保留最近 3 条工具消息
  - **自动压缩**：当上下文超过阈值时，LLM 生成摘要并替换历史
- **会话持久化**：全量对话以 JSONL 格式保存，支持会话恢复与重放

### 🛠 完整工具系统
- **10 个内置工具**：文件读写、编辑、目录浏览、内容搜索、Shell 执行、任务委托等
- **可扩展设计**：支持自定义工具插件，通过继承 `Tool` 基类实现
- **智能结果格式化**：工具结果自动提取摘要，保障上下文高效利用

### 🎯 高级功能
- **Subagent 系统**：支持 4 种类型的任务委托（通用、探索、总结、规划），独立上下文隔离
- **Skill 系统**：两层 Skill 加载机制，LLM 可按需加载专业领域知识
- **CODE_LAW 项目规则**：通过 `/init` 自动生成项目规则文件，注入上下文指导 Agent 遵循项目规范
- **交互式 CLI**：基于 Rich 框架的美观终端 UI（Gruvbox Dark 主题），实时显示 ReAct 步骤

## 🚀 快速开始

### 安装依赖
```bash
uv sync
```

### 配置环境
```bash
# 创建 .env 文件
cp .env.example .env

# 配置需要的 LLM 提供商
export LLM_PROVIDER=zhipu          # 或 openai, deepseek 等
export LLM_MODEL_ID=glm-4.7
export LLM_API_KEY=your_api_key
```

### 运行代理
```bash
# 启动交互式会话
PYTHONPATH=. python main.py

# 使用指定模型
PYTHONPATH=. python main.py --provider zhipu --model glm-4.7

# 恢复之前的会话（交互式选择）
PYTHONPATH=. python main.py       # 输入 /resume
```

### 内置命令
- `/init` - 分析当前项目，生成 CODE_LAW.md 项目规则文件
- `/help` - 显示帮助信息
- `/status` - 显示当前会话状态
- `/skills` - 列出可用的 Skill
- `/compact` - 手动触发上下文压缩
- `/clear` - 清空当前会话
- `/rollback` - 回退到历史消息点
- `/resume` - 恢复之前的会话
- `/quit` - 退出程序

## 📊 架构设计

### 模块组织
```
core/               - 核心引擎（Agent、LLM、消息、异常）
├─ agent.py        - Agent 基类
├─ llm.py          - LLM 客户端（支持 10+ 提供商）
├─ message.py      - 消息模型（兼容 OpenAI 格式）
├─ context_engine/ - 上下文管理、压缩、历史记录
└─ skills/         - Skill 加载系统

tools/              - 工具系统
├─ base.py         - 工具的抽象基类
├─ registry.py     - 工具注册表
└─ builtin/        - 10 个内置工具

agents/             - 代理实现
└─ achen_code.py   - AchenCode 代理（ReAct 主循环）

ui/                 - 终端 UI
├─ console.py      - Rich Console 单例
├─ components.py   - 渲染组件
├─ theme.py        - Gruvbox Dark 主题
└─ formatter.py    - 工具结果格式化

session/            - 会话管理
├─ transcript.py   - 对话持久化（JSONL）
└─ transcript_reader.py - 会话恢复
```

### ReAct 循环核心流程
1. **构建消息**：系统提示 + 工具描述 + CODE_LAW 项目规则 + 对话历史
2. **调用 LLM**：获取 LLM 响应和工具调用
3. **检查压缩**：若上下文超限，触发自动压缩
4. **执行工具**：逐个执行工具调用，收集结果
5. **循环直到结束**：无工具调用时返回最终响应

## 📈 完整测试覆盖

```bash
# 运行全部测试
uv run pytest tests/ -v

# 运行特定测试文件
uv run pytest tests/test_achen_code.py -v

# 覆盖率报告
uv run pytest tests/ --cov=core --cov=tools --cov-report=term-missing
```

覆盖范围：Agent 核心、工具系统、LLM 交互、上下文管理、UI 组件、会话管理等。

## 🛠 扩展指南

### 添加新工具
1. 在 `tools/builtin/your_tool.py` 中继承 `Tool` 类
2. 实现 `run()` 和 `get_parameters()` 方法
3. 在 `agents/achen_code.py` 中注册工具
4. 添加单元测试

### 添加新 Skill
1. 创建 `skills/<skill-name>/SKILL.md`
2. 编写 YAML 前置和 Skill 内容
3. 自动被 SkillLoader 发现

## 📝 主要设计模式

- **ReAct 模式**：推理与行动的循环迭代
- **工具调用系统**：基于 OpenAI Function Calling 标准
- **Subclass 覆盖 UI**：Agent 核心与 UI 完全解耦
- **两层上下文压缩**：微压缩 + 自动压缩
- **分层上下文注入**：系统提示（L1）+ CODE_LAW 项目规则（L2）+ 对话历史（L3）
- **异步 Subagent**：独立上下文的任务委托

## 🎓 学习价值

- 深入理解 **ReAct Agent 架构**
- 学习 **LLM 工程**：多提供商集成、Function Calling
- 掌握 **上下文管理**：大模型长链推理的记忆控制
- 体验 **高级 CLI 设计**：Rich 框架、交互式会话管理
- 研究 **可扩展系统**：工具、Skill、Subagent 的模块化设计

## 📄 配置选项

所有配置通过 `.env` 或环境变量：

| 参数 | 默认值 | 说明 |
|-----|--------|------|
| `LLM_PROVIDER` | - | LLM 提供商（openai, zhipu, deepseek 等） |
| `LLM_MODEL_ID` | - | 模型 ID |
| `LLM_API_KEY` | - | API 密钥 |
| `MAX_STEPS` | 50 | ReAct 循环最大步数 |
| `CONTEXT_WINDOW` | 128000 | LLM 上下文窗口大小 |
| `COMPRESSION_THRESHOLD` | 0.8 | 自动压缩触发比例 |
| `SUMMARY_TIMEOUT` | 120 | 摘要生成超时（秒） |

## 📄 许可证

MIT

## 👨‍💻 作者

学习项目，重点关注代码可读性和教学价值。

## 📸 截图

### 启动界面

![启动界面](docs/assets/launch.png)

### Todo 示例

![Todo 示例](docs/assets/todo_example.png)
