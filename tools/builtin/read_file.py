"""Read File 工具"""
from typing import Dict, Any, List
from pathlib import Path
from tools.base import Tool, ToolResult, ToolParameter

class ReadFileTool(Tool):
    name = "read_file"
    description = "读取文件内容"
    parameters = [ToolParameter(name="path", type="string", description="文件路径", required=True)]

    def __init__(self, project_root: Path):
        super().__init__(
            name=self.name,
            description=self.description,
            project_root=project_root,
        )

    def get_parameters(self) -> List[ToolParameter]:
        return self.parameters

    def run(self, params: Dict[str, Any]) -> ToolResult:
        path = params.get("path")
        if not path:
            return ToolResult(status="error", error="路径不能为空")
        try:
            # 解析文件路径（相对于工作目录）
            file_path = Path(path)
            if not file_path.is_absolute():
                file_path = self._working_dir / file_path

            # 检查是否是目录
            if file_path.is_dir():
                return ToolResult(status="error", error=f"路径是目录，不是文件: {path}")

            # 读取文件内容
            content = file_path.read_text(encoding="utf-8")
            return ToolResult(status="success", text=content)
        except Exception as e:
            return ToolResult(status="error", error=f"读取失败: {str(e)}")
