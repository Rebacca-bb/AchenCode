"""TodoWrite 工具 - LLM 自主跟踪任务进度"""

from typing import Dict, Any, List
from tools.base import Tool, ToolResult, ToolParameter
from tools.builtin.todo_manager import TodoManager


class TodoWriteTool(Tool):
    name = "todo_write"
    description = "跟踪当前任务的进度，创建和更新待办事项"
    parameters = [
        ToolParameter(name="todos", type="array", description="待办事项列表，每个包含 content, status, activeForm", required=True),
    ]

    def __init__(self, todo_manager: TodoManager):
        super().__init__(name=self.name, description=self.description)
        self._todo_manager = todo_manager

    def get_parameters(self) -> List[ToolParameter]:
        return self.parameters

    def run(self, params: Dict[str, Any]) -> ToolResult:
        todos = params.get("todos")
        if todos is None:
            return ToolResult(status="error", error="todos 参数不能为空")
        if not isinstance(todos, list):
            return ToolResult(status="error", error="todos 必须是数组")

        result_text = self._todo_manager.update(todos)
        if "错误" in result_text:
            return ToolResult(status="error", error=result_text)

        return ToolResult(status="success", text=result_text)

    def to_openai_format(self) -> Dict[str, Any]:
        """覆盖基类，为 array 类型添加 items schema"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "todos": {
                            "type": "array",
                            "description": "待办事项列表",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "content": {
                                        "type": "string",
                                        "description": "任务描述",
                                    },
                                    "status": {
                                        "type": "string",
                                        "enum": ["pending", "in_progress", "completed"],
                                        "description": "任务状态",
                                    },
                                    "activeForm": {
                                        "type": "string",
                                        "description": "进行时形式（如 '读取文件中'）",
                                    },
                                },
                                "required": ["content", "status", "activeForm"],
                            },
                        },
                    },
                    "required": ["todos"],
                },
            }
        }
