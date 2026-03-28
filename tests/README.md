# AchenCode 测试指南

## 测试结构

```
tests/
├── __init__.py                    # 包初始化
├── conftest.py                    # pytest 配置和共享 fixtures
├── run_all_tests.py               # 测试运行脚本
├── utils/                         # 测试辅助工具
│   ├── __init__.py
│   └── test_helpers.py            # 测试辅助函数
├── test_config.py                 # Config 配置测试
├── test_context_builder.py        # ContextBuilder 测试
├── test_history_manager.py        # HistoryManager 测试
├── test_message.py                # Message 类测试
├── test_bash_tool.py              # Bash 工具测试
├── test_read_file_tool.py         # Read File 工具测试
├── test_write_file_tool.py        # Write File 工具测试
└── test_tool_registry.py          # ToolRegistry 测试
```

## 运行测试

### 运行所有测试

```bash
# 使用 pytest
pytest tests/

# 或使用测试脚本
python tests/run_all_tests.py

# 详细输出
pytest tests/ -v

# 带进度条
pytest tests/ --tb=short
```

### 运行特定测试文件

```bash
# 运行单个测试文件
pytest tests/test_bash_tool.py

# 运行多个测试文件
pytest tests/test_bash_tool.py tests/test_read_file_tool.py
```

### 运行特定测试

```bash
# 运行包含关键词的测试
pytest tests/ -k "bash"

# 运行特定测试函数
pytest tests/test_bash_tool.py::test_execute_simple_command

# 运行标记的测试（如果有标记）
pytest tests/ -m "unit"
```

### 查看测试覆盖率

```bash
# 安装 pytest-cov
pip install pytest-cov

# 运行测试并生成覆盖率报告
pytest tests/ --cov=core --cov=tools --cov-report=term-missing

# 生成 HTML 报告
pytest tests/ --cov=core --cov=tools --cov-report=html
```

## TDD 开发流程

### 1. 编写测试

在开发新功能前，先编写测试：

```python
# tests/test_new_feature.py
def test_new_feature():
    """测试新功能"""
    # TODO: 实现新功能
    assert True
```

### 2. 运行测试（失败）

```bash
pytest tests/test_new_feature.py -v
```

### 3. 实现功能

让测试通过的最小实现：

```python
# core/new_feature.py
def new_feature():
    return True
```

### 4. 运行测试（通过）

```bash
pytest tests/test_new_feature.py -v
```

### 5. 重构优化

在测试保护下重构代码。

## 编写测试的最佳实践

### 1. 测试命名

```python
# ✅ 好的命名
def test_execute_simple_command():
    pass

def test_interactive_command_blocked():
    pass

# ❌ 不好的命名
def test1():
    pass

def test_command():
    pass
```

### 2. 测试结构

```python
def test_something():
    """测试简短描述"""
    # Arrange (准备)
    tool = BashTool()

    # Act (执行)
    result = tool.run({"command": "echo test"})

    # Assert (断言)
    assert result.status == "success"
```

### 3. 使用 fixtures

```python
@pytest.fixture
def temp_project():
    """临时项目 fixture"""
    with create_temp_project() as project:
        yield project

def test_with_temp_project(temp_project):
    """使用 fixture"""
    temp_project.create_file("test.txt", "content")
```

### 4. 测试边界条件

```python
def test_normal_case():
    """测试正常情况"""
    pass

def test_empty_input():
    """测试空输入"""
    pass

def test_invalid_input():
    """测试无效输入"""
    pass

def test_edge_case():
    """测试边界情况"""
    pass
```

## 常用 pytest 参数

```bash
-v                # 详细输出
-s                # 显示 print 输出
--tb=short        # 简短的 traceback
--tb=long         # 完整的 traceback
-k "keyword"      # 只运行匹配的测试
-x                # 遇到失败立即停止
--lf              # 上次失败的测试优先
--ff              # 失败的测试优先
-vv               # 更详细的输出
```

## 当前测试覆盖

- ✅ core/config.py - Config 配置管理
- ✅ core/message.py - Message 消息类
- ✅ core/context_engine/context_builder.py - ContextBuilder
- ✅ core/context_engine/history_manager.py - HistoryManager
- ✅ tools/base.py - Tool 基类
- ✅ tools/registry.py - ToolRegistry
- ✅ tools/builtin/bash.py - Bash 工具（含安全检查）
- ✅ tools/builtin/read_file.py - ReadFile 工具
- ✅ tools/builtin/write_file.py - WriteFile 工具

## 待添加测试

- ⏳ core/llm.py - HelloAgentsLLM
- ⏳ core/agent.py - Agent 基类
- ⏳ agents/achen_code.py - AchenCode Agent
- ⏳ 集成测试 - 完整的 ReAct 循环测试
