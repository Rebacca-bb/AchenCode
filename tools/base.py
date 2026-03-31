"""工具基类与响应协议支持

遵循《通用工具响应协议》，所有工具返回必须使用标准信封结构。
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Any, List, Optional
from pathlib import Path
import json

from pydantic import BaseModel


# =============================================================================
# 响应协议枚举与常量
# =============================================================================

class ToolStatus(str, Enum):
    """
    工具运行状态枚举（遵循《通用工具响应协议》）

    - SUCCESS: 任务完全按预期执行，无截断、无回退、无错误
    - PARTIAL: 结果可用但有"折扣"（截断/回退/部分失败）
    - ERROR: 无法提供有效结果（致命错误）
    """
    SUCCESS = "success"
    PARTIAL = "partial"
    ERROR = "error"


class ErrorCode(str, Enum):
    """
    标准错误码枚举（遵循《通用工具响应协议》）
    """
    NOT_FOUND = "NOT_FOUND"
    ACCESS_DENIED = "ACCESS_DENIED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    INVALID_PARAM = "INVALID_PARAM"
    TIMEOUT = "TIMEOUT"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    EXECUTION_ERROR = "EXECUTION_ERROR"
    IS_DIRECTORY = "IS_DIRECTORY"
    BINARY_FILE = "BINARY_FILE"
    CONFLICT = "CONFLICT"


# =============================================================================
# 工具参数定义
# =============================================================================

class ToolParameter(BaseModel):
    """工具参数定义

    支持简单类型（string/integer/boolean）和嵌套类型：
    - array 类型：通过 items 指定数组元素 schema
    - object 类型：通过 properties 指定子属性 schema
    - enum 约束：通过 enum 限制取值范围
    """
    name: str
    type: str
    description: str = ""
    required: bool = True
    default: Any = None
    enum: Optional[List[str]] = None
    items: Optional[Dict[str, Any]] = None
    properties: Optional[Dict[str, Any]] = None


class ToolResult(BaseModel):
    """工具结果"""
    status: str = "success"
    text: str = ""
    error: Optional[str] = None

    def to_dict(self):
        return {"status": self.status, "text": self.text, "error": self.error}


# =============================================================================
# 工具基类
# =============================================================================

class Tool(ABC):
    """
    工具基类（遵循《通用工具响应协议》）

    所有工具必须继承此基类，并使用标准响应方法返回结果。
    """

    def __init__(
        self,
        name: str,
        description: str,
        project_root: Optional[Path] = None,
        working_dir: Optional[Path] = None,
    ):
        """
        初始化工具

        Args:
            name: 工具名称
            description: 工具描述
            project_root: 项目根目录（必须由框架注入）
            working_dir: 工作目录（默认等于 project_root）
        """
        self.name = name
        self.description = description

        # 路径注入（框架统一管理，避免工具自行猜测）
        if project_root is not None:
            self._project_root = Path(project_root).resolve()
        else:
            self._project_root = None

        if working_dir is not None:
            self._working_dir = Path(working_dir).resolve()
        elif self._project_root is not None:
            self._working_dir = self._project_root
        else:
            self._working_dir = None

    @abstractmethod
    def run(self, parameters: Dict[str, Any]) -> str:
        """
        执行工具（必须实现）

        Args:
            parameters: 工具参数字典

        Returns:
            JSON 格式的响应字符串（必须符合《通用工具响应协议》）
        """
        pass

    @abstractmethod
    def get_parameters(self) -> List[ToolParameter]:
        """获取工具参数定义（必须实现）"""
        pass

    def get_cwd_rel(self) -> str:
        """
        获取工作目录相对于项目根目录的路径

        用于填充 context.cwd 字段。

        Returns:
            相对路径字符串（失败时返回 "."）
        """
        if self._working_dir is None or self._project_root is None:
            return "."
        try:
            rel = self._working_dir.relative_to(self._project_root)
            return str(rel) if str(rel) else "."
        except ValueError:
            return "."

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": [param.dict() for param in self.get_parameters()]
        }

    def to_openai_format(self) -> Dict[str, Any]:
        """转换为 OpenAI function calling 格式"""
        properties = {}
        required = []

        for param in self.get_parameters():
            schema: Dict[str, Any] = {"type": param.type, "description": param.description}
            if param.enum:
                schema["enum"] = param.enum
            if param.items:
                schema["items"] = param.items
            if param.properties:
                schema["properties"] = param.properties
            if param.default is not None:
                schema["default"] = param.default
            properties[param.name] = schema
            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
        }

    def __str__(self) -> str:
        return f"Tool(name={self.name})"

    def __repr__(self) -> str:
        return self.__str__()
