"""Edit File 工具 - 精确字符串替换

参考 learn-claude-code 的 edit_file 实现：
- 精确字符串匹配（非正则）
- 只替换第一次出现（安全性）
- 路径安全校验
"""
from typing import Dict, Any, List
from pathlib import Path
from tools.base import Tool, ToolResult, ToolParameter


class EditFileTool(Tool):
    name = "edit_file"
    description = "精确替换文件中的文本（仅替换第一次匹配）"
    parameters = [
        ToolParameter(name="path", type="string", description="文件路径", required=True),
        ToolParameter(name="old_text", type="string", description="要查找的精确文本（必须完全匹配）", required=True),
        ToolParameter(name="new_text", type="string", description="替换后的文本", required=True),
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
        old_text = params.get("old_text")
        new_text = params.get("new_text")

        # 参数校验
        if not path:
            return ToolResult(status="error", error="路径不能为空")
        if old_text is None:
            return ToolResult(status="error", error="old_text 不能为空")
        if new_text is None:
            return ToolResult(status="error", error="new_text 不能为空")

        try:
            file_path = Path(path)
            if not file_path.is_absolute():
                file_path = self._working_dir / file_path

            # 文件存在性检查
            if not file_path.exists():
                return ToolResult(status="error", error=f"文件不存在: {path}")

            if file_path.is_dir():
                return ToolResult(status="error", error=f"路径是目录，不是文件: {path}")

            # 读取文件内容
            content = file_path.read_text(encoding="utf-8")

            # 精确匹配检查
            if old_text not in content:
                return ToolResult(status="error", error=f"未在文件中找到指定文本")

            # 统计出现次数
            count = content.count(old_text)

            # 只替换第一次出现
            new_content = content.replace(old_text, new_text, 1)

            # 写回文件
            file_path.write_text(new_content, encoding="utf-8")

            # 构建结果信息
            old_lines = old_text.count("\n") + 1
            new_lines = new_text.count("\n") + 1
            line_diff = new_lines - old_lines

            msg = f"已编辑: {path}（第 1/{count} 处匹配，"
            if line_diff > 0:
                msg += f"+{line_diff} 行）"
            elif line_diff < 0:
                msg += f"{line_diff} 行）"
            else:
                msg += "行数不变）"

            return ToolResult(status="success", text=msg)

        except Exception as e:
            return ToolResult(status="error", error=f"编辑失败: {str(e)}")
