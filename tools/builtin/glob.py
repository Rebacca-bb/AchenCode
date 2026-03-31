"""glob 工具 - 使用 glob 模式搜索文件名

安全、可控、可复现。内置熔断机制防止过大搜索。
"""

import fnmatch
import os
import time
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from tools.base import Tool, ToolParameter, ToolResult
from prompts.tools_prompts.glob_prompt import glob_prompt

logger = logging.getLogger(__name__)

# 总是忽略的目录
ALWAYS_IGNORE = {
    ".git", ".hg", ".svn", "__pycache__",
    "node_modules", "target", "build", "dist",
    ".idea", ".vscode", ".DS_Store", "venv", ".venv",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox",
    ".cache", "site-packages",
}

MAX_VISITED_ENTRIES = 20_000
MAX_DURATION_MS = 2_000


class GlobTool(Tool):
    """使用 glob 模式搜索文件名"""

    name = "glob"

    def __init__(self, project_root: Path):
        super().__init__(
            name=self.name,
            description=glob_prompt,
            project_root=project_root,
        )

    def run(self, parameters: Dict[str, Any]) -> ToolResult:
        pattern = parameters.get("pattern", "")
        if not pattern or not str(pattern).strip():
            return ToolResult(status="error", error="pattern 参数不能为空")

        path = parameters.get("path", ".")
        limit = parameters.get("limit", 50)
        include_hidden = parameters.get("include_hidden", False)
        include_ignored = parameters.get("include_ignored", False)

        if not isinstance(limit, int) or limit < 1 or limit > 200:
            return ToolResult(status="error", error="limit 必须是 1-200 之间的整数")

        # 路径解析与沙箱校验
        try:
            input_path = Path(path)
            if input_path.is_absolute():
                root = input_path.resolve()
            else:
                root = (self._project_root / input_path).resolve()
            root.relative_to(self._project_root)
        except ValueError:
            return ToolResult(status="error", error="路径必须在项目根目录内")
        except OSError as e:
            return ToolResult(status="error", error=f"搜索失败: {e}")

        if not root.exists():
            return ToolResult(status="error", error=f"搜索目录不存在: {path}")
        if not root.is_dir():
            return ToolResult(status="error", error=f"'{path}' 不是目录")

        # 搜索
        start_time = time.monotonic()
        pattern_normalized = pattern.replace("\\", "/").strip()
        visited_count = 0
        matches: List[str] = []
        truncated = False
        aborted_reason: Optional[str] = None

        try:
            for current_root, dirs, files in os.walk(root, topdown=True):
                dirs.sort()
                files.sort()

                # 剪枝
                if not include_ignored:
                    dirs[:] = [d for d in dirs if d not in ALWAYS_IGNORE]
                if not include_hidden:
                    dirs[:] = [d for d in dirs if not d.startswith(".")]

                visited_count += 1
                if self._should_abort(start_time, visited_count):
                    aborted_reason = self._abort_reason(start_time, visited_count)
                    break

                for filename in files:
                    visited_count += 1
                    if self._should_abort(start_time, visited_count):
                        aborted_reason = self._abort_reason(start_time, visited_count)
                        break

                    if not include_hidden and filename.startswith("."):
                        continue

                    # 相对于搜索起点的路径（用于匹配）
                    rel_match = (Path(current_root).resolve().relative_to(root) / filename).as_posix()
                    # 相对于项目根目录的路径（用于展示）
                    rel_display = (Path(current_root).resolve().relative_to(self._project_root) / filename).as_posix()

                    if self._match_pattern(rel_match, pattern_normalized):
                        matches.append(rel_display)
                        if len(matches) >= limit:
                            truncated = True
                            break

                if aborted_reason or truncated:
                    break
        except Exception as e:
            return ToolResult(status="error", error=f"搜索失败: {e}")

        time_ms = int((time.monotonic() - start_time) * 1000)

        # 构建文本
        has_results = len(matches) > 0
        if has_results:
            lines = [f"找到 {len(matches)} 个匹配 '{pattern_normalized}' 的文件（在 '{path}' 中）"]
        else:
            lines = [f"未找到匹配 '{pattern_normalized}' 的文件（在 '{path}' 中）"]

        lines.append(f"(扫描 {visited_count} 条目，耗时 {time_ms}ms)")

        if truncated:
            lines.append(f"[截断: 仅显示前 {limit} 个匹配。请缩小范围或增大 limit。]")
        elif aborted_reason == "count_limit":
            msg = "结果不完整" if has_results else "未找到结果"
            lines.append(f"[停止: 扫描条目过多（{msg}）。请使用更精确的 path。]")
        elif aborted_reason == "time_limit":
            msg = "结果不完整" if has_results else "未找到结果"
            lines.append(f"[超时: 搜索超过 2 秒（{msg}）。请使用更精确的 path。]")

        if has_results:
            lines.append("")
            lines.extend(matches)

        # 状态判定
        if not has_results and aborted_reason:
            status = "error"
        elif truncated or aborted_reason:
            status = "partial"
        else:
            status = "success"

        return ToolResult(status=status, text="\n".join(lines))

    def _should_abort(self, start_time: float, visited_count: int) -> bool:
        if visited_count > MAX_VISITED_ENTRIES:
            return True
        if (time.monotonic() - start_time) * 1000 > MAX_DURATION_MS:
            return True
        return False

    def _abort_reason(self, start_time: float, visited_count: int) -> Optional[str]:
        if visited_count > MAX_VISITED_ENTRIES:
            return "count_limit"
        if (time.monotonic() - start_time) * 1000 > MAX_DURATION_MS:
            return "time_limit"
        return None

    def _match_pattern(self, rel_posix: str, pattern: str) -> bool:
        """使用 fnmatch 进行 glob 匹配，确保 * 不跨目录"""
        cleaned = self._strip_prefix(pattern)
        converted = self._convert_glob(cleaned)

        if fnmatch.fnmatch(rel_posix, converted):
            return True
        # **/ 可匹配 0 层
        if cleaned.startswith("**/"):
            zero_layer = self._convert_glob(cleaned[3:])
            if fnmatch.fnmatch(rel_posix, zero_layer):
                return True
        return False

    def _convert_glob(self, pattern: str) -> str:
        """将 glob 模式转为 fnmatch 兼容：* → [^/]*，** → *"""
        result = []
        i = 0
        n = len(pattern)
        while i < n:
            if pattern[i] == '*' and i + 1 < n and pattern[i + 1] == '*':
                result.append('*')
                i += 2
            elif pattern[i] == '*':
                result.append('[^/]*')
                i += 1
            elif pattern[i] == '?':
                result.append('[^/]')
                i += 1
            else:
                result.append(pattern[i])
                i += 1
        return ''.join(result)

    def _strip_prefix(self, pattern: str) -> str:
        cleaned = pattern
        while cleaned.startswith("./"):
            cleaned = cleaned[2:]
        while cleaned.startswith("/"):
            cleaned = cleaned[1:]
        return cleaned

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="pattern", type="string",
                          description="Glob 模式，例如 '**/*.py'", required=True),
            ToolParameter(name="path", type="string",
                          description="搜索起始目录", required=False, default="."),
            ToolParameter(name="limit", type="integer",
                          description="最大返回结果数（1-200）", required=False, default=50),
            ToolParameter(name="include_hidden", type="boolean",
                          description="是否包含隐藏文件", required=False, default=False),
            ToolParameter(name="include_ignored", type="boolean",
                          description="是否遍历忽略的目录", required=False, default=False),
        ]
