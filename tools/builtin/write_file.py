"""Write File 工具"""
from typing import Dict, Any, List
from pathlib import Path
from tools.base import Tool, ToolResult, ToolParameter

class WriteFileTool(Tool):
    name = "write_file"
    description = "写入文件"
    parameters = [
        ToolParameter(name="path", type="string", description="文件路径", required=True),
        ToolParameter(name="content", type="string", description="内容", required=True),
    ]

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
        content = params.get("content", "")
        if not path:
            return ToolResult(status="error", error="路径不能为空")
        try:
            # 解析文件路径（相对于工作目录）
            file_path = Path(path)
            if not file_path.is_absolute():
                file_path = self._working_dir / file_path

            # 创建父目录
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 写入文件
            file_path.write_text(content, encoding="utf-8")
            return ToolResult(status="success", text=f"已写入: {path}")
        except Exception as e:
            return ToolResult(status="error", error=f"写入失败: {str(e)}")
