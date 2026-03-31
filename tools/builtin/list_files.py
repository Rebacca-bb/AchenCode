"""list_files 工具 - 安全的目录浏览

支持分页、隐藏文件过滤、自定义 ignore 模式。
"""

import os
import fnmatch
import logging
from pathlib import Path
from typing import Any, Dict, List

from tools.base import Tool, ToolParameter, ToolResult
from prompts.tools_prompts.list_files_prompt import list_files_prompt

logger = logging.getLogger(__name__)

# 默认忽略的目录/文件
DEFAULT_IGNORE = {
    "node_modules", "target", "build", "dist",
    "venv", "__pycache__", ".git", ".hg", ".svn",
    ".idea", ".vscode", ".DS_Store", ".venv",
}


class ListFilesTool(Tool):
    """安全的目录浏览工具，支持分页与过滤"""

    name = "list_files"

    def __init__(self, project_root: Path):
        super().__init__(
            name=self.name,
            description=list_files_prompt,
            project_root=project_root,
        )

    def run(self, parameters: Dict[str, Any]) -> ToolResult:
        path = parameters.get("path", ".")
        offset = parameters.get("offset", 0)
        limit = parameters.get("limit", 100)
        include_hidden = parameters.get("include_hidden", False)
        ignore = parameters.get("ignore") or []

        # 参数校验
        if not isinstance(offset, int) or offset < 0:
            return ToolResult(status="error", error="offset 必须是非负整数")
        if not isinstance(limit, int) or limit < 1 or limit > 200:
            return ToolResult(status="error", error="limit 必须是 1-200 之间的整数")

        # 路径解析与沙箱校验
        try:
            input_path = Path(path)
            if input_path.is_absolute():
                target = input_path.resolve()
            else:
                target = (self._working_dir / input_path).resolve()
            target.relative_to(self._project_root)
        except ValueError:
            return ToolResult(status="error", error="路径必须在项目根目录内")
        except OSError as e:
            return ToolResult(status="error", error=f"无效路径: {e}")

        if not target.exists():
            return ToolResult(status="error", error=f"路径不存在: {path}")
        if not target.is_dir():
            return ToolResult(status="error", error=f"'{path}' 是文件，不是目录。请使用 read_file 工具查看内容。")

        # 列出目录内容
        try:
            items = self._list_items(target, include_hidden, ignore)
        except PermissionError:
            return ToolResult(status="error", error=f"无权限访问: {path}")

        # 分页
        total = len(items)
        start = min(offset, total)
        end = min(offset + limit, total)
        page_items = items[start:end]

        # 构建文本
        dirs_count = sum(1 for i in items if i["type"] == "dir")
        files_count = total - dirs_count
        truncated = end < total

        lines = [f"列出 '{path}' 中的 {len(page_items)} 个条目"]
        lines.append(f"(共 {total} 项: {dirs_count} 个目录, {files_count} 个文件)")
        if truncated:
            lines.append(f"[截断: 显示 {start}-{end}，共 {total} 项。使用 offset={end} 查看下一页。]")
        lines.append("")
        for item in page_items:
            display = item["path"]
            if item["type"] == "dir":
                display += "/"
            lines.append(display)

        status = "partial" if truncated else "success"
        return ToolResult(status=status, text="\n".join(lines))

    def _list_items(self, target: Path, include_hidden: bool, ignore: List[str]) -> List[Dict]:
        """列出目录条目，应用过滤规则"""
        items = []
        with os.scandir(target) as it:
            for entry in it:
                name = entry.name

                # 隐藏文件过滤
                if not include_hidden and name.startswith("."):
                    continue
                if not include_hidden and name in DEFAULT_IGNORE:
                    continue

                # 自定义 ignore 匹配
                if ignore:
                    if any(fnmatch.fnmatch(name, pattern) for pattern in ignore):
                        continue

                # 判断类型
                if entry.is_symlink():
                    item_type = "link"
                elif entry.is_dir():
                    item_type = "dir"
                else:
                    item_type = "file"

                # 计算相对路径
                try:
                    rel = entry.path if Path(entry.path).is_absolute() else str(target / name)
                    rel_path = str(Path(rel).resolve().relative_to(self._project_root))
                except (ValueError, OSError):
                    rel_path = name

                items.append({
                    "name": name,
                    "type": item_type,
                    "path": rel_path,
                    "is_dir": item_type == "dir",
                })

        # 目录在前，文件在后，同类型按名称排序
        items.sort(key=lambda x: (0 if x["is_dir"] else 1, x["name"].lower()))
        return items

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="path", type="string",
                          description="目录路径（相对于项目根目录）", required=False, default="."),
            ToolParameter(name="offset", type="integer",
                          description="分页起始索引（>=0）", required=False, default=0),
            ToolParameter(name="limit", type="integer",
                          description="返回的最大条目数（1-200）", required=False, default=100),
            ToolParameter(name="include_hidden", type="boolean",
                          description="是否包含隐藏文件", required=False, default=False),
            ToolParameter(name="ignore", type="array",
                          description="要忽略的 glob 模式列表", required=False, default=None),
        ]
