"""grep 工具 - 搜索文件内容

优先使用 ripgrep，不可用时回退到 Python re + os.walk。
"""

import os
import re
import shutil
import subprocess
import time
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict

from tools.base import Tool, ToolParameter, ToolResult
from prompts.tools_prompts.grep_prompt import grep_prompt

logger = logging.getLogger(__name__)

ALWAYS_IGNORE = {
    ".git", "node_modules", "dist", "build", "__pycache__",
    ".venv", "venv", ".idea", ".vscode", ".DS_Store",
    ".hg", ".svn", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    ".tox", ".cache", "site-packages",
}

MAX_RESULTS = 100
TIMEOUT_SEC = 2.0


class MatchItem(TypedDict):
    file: str
    line: int
    text: str


class GrepTool(Tool):
    """搜索文件内容（rg 优先，Python 回退）"""

    name = "grep"

    def __init__(self, project_root: Path):
        super().__init__(
            name=self.name,
            description=grep_prompt,
            project_root=project_root,
        )

    def run(self, parameters: Dict[str, Any]) -> ToolResult:
        pattern = parameters.get("pattern", "")
        if not isinstance(pattern, str) or not pattern.strip():
            return ToolResult(status="error", error="pattern 参数不能为空")

        path = parameters.get("path", ".")
        include = parameters.get("include")
        case_sensitive = parameters.get("case_sensitive", False)

        if include is not None and not isinstance(include, str):
            return ToolResult(status="error", error="include 必须是字符串")

        # 路径解析与沙箱校验
        try:
            abs_root = self._resolve_search_root(path)
        except ValueError:
            return ToolResult(status="error", error="路径必须在项目根目录内")
        except OSError as e:
            return ToolResult(status="error", error=f"搜索失败: {e}")

        if not abs_root.exists():
            return ToolResult(status="error", error=f"搜索目录不存在: {path}")
        if not abs_root.is_dir():
            return ToolResult(status="error", error=f"'{path}' 不是目录")

        matches: List[MatchItem] = []
        aborted_reason: Optional[str] = None
        fallback_used = False

        # 优先使用 ripgrep
        start_time = time.monotonic()
        rg_available = shutil.which("rg") is not None

        if rg_available:
            try:
                matches = self._run_rg(abs_root, pattern, include, case_sensitive)
            except subprocess.TimeoutExpired:
                aborted_reason = "timeout"
            except ValueError as e:
                return ToolResult(status="error", error=f"无效的正则表达式: {e}")
            except Exception:
                fallback_used = True
        else:
            fallback_used = True

        # Python 回退
        if fallback_used:
            try:
                flags = 0 if case_sensitive else re.IGNORECASE
                regex = re.compile(pattern, flags=flags)
                matches, py_aborted = self._run_python_search(
                    abs_root, regex, include, start_time
                )
                if py_aborted:
                    aborted_reason = py_aborted
            except re.error as e:
                return ToolResult(status="error", error=f"无效的正则表达式: {e}")
            except Exception as e:
                return ToolResult(status="error", error=f"搜索失败: {e}")

        # 按修改时间降序排序
        self._sort_by_mtime(matches)

        # 截断
        truncated = len(matches) > MAX_RESULTS
        if truncated:
            matches = matches[:MAX_RESULTS]

        time_ms = int((time.monotonic() - start_time) * 1000)

        # 构建文本
        has_results = len(matches) > 0
        unique_files = len({m["file"] for m in matches})

        lines = []
        if has_results:
            lines.append(f"找到 {len(matches)} 个匹配（{unique_files} 个文件），模式: '{pattern}'")
        else:
            lines.append(f"未找到匹配，模式: '{pattern}'")

        lines.append(f"(按修改时间降序排序，耗时 {time_ms}ms)")

        if truncated:
            lines.append(f"[截断: 仅显示前 {MAX_RESULTS} 条。请缩小范围。]")
        if aborted_reason == "timeout":
            msg = "结果不完整" if has_results else "未找到结果"
            lines.append(f"[超时: 搜索超过 {TIMEOUT_SEC} 秒（{msg}）。]")
        if fallback_used:
            lines.append("[提示: ripgrep 不可用，使用 Python 回退（较慢）。]")

        if has_results:
            lines.append("")
            for item in matches:
                lines.append(f"{item['file']}:{item['line']}: {item['text']}")

        # 状态判定
        if not has_results and aborted_reason:
            status = "error"
        elif truncated or aborted_reason or fallback_used:
            status = "partial"
        else:
            status = "success"

        return ToolResult(status=status, text="\n".join(lines))

    def _resolve_search_root(self, path: str) -> Path:
        input_path = Path(path)
        if input_path.is_absolute():
            root = input_path.resolve()
        else:
            root = (self._project_root / input_path).resolve()
        root.relative_to(self._project_root)
        return root

    def _run_rg(
        self, abs_root: Path, pattern: str,
        include: Optional[str], case_sensitive: bool,
    ) -> List[MatchItem]:
        """使用 ripgrep 执行搜索"""
        rel_root = str(abs_root.relative_to(self._project_root)) or "."

        cmd = [
            "rg", "--json", "--no-heading", "--line-number",
            "--with-filename", "--color", "never",
        ]
        if not case_sensitive:
            cmd.append("-i")
        if include:
            cmd.extend(["--glob", include.replace("\\", "/").strip()])

        # 忽略目录
        for entry in sorted(ALWAYS_IGNORE):
            if entry.startswith("."):
                cmd.extend(["--glob", f"!**/{entry}/**"])
            else:
                cmd.extend(["--glob", f"!**/{entry}/**"])

        cmd.extend(["--", pattern, rel_root])

        result = subprocess.run(
            cmd, cwd=str(self._project_root),
            capture_output=True, text=True, timeout=TIMEOUT_SEC,
        )

        if result.returncode == 2:
            raise ValueError(result.stderr.strip() or "ripgrep 失败")

        return self._parse_rg_output(result.stdout)

    def _parse_rg_output(self, output: str) -> List[MatchItem]:
        """解析 ripgrep JSON 输出"""
        import json
        matches: List[MatchItem] = []
        if not output:
            return matches
        for line in output.splitlines():
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("type") != "match":
                continue
            data = obj.get("data", {})
            path_text = (data.get("path") or {}).get("text", "")
            line_num = data.get("line_number", 0)
            line_text = (data.get("lines") or {}).get("text", "")
            if not path_text or not line_num or line_text is None:
                continue
            # 转为相对路径
            file_path = Path(path_text)
            if file_path.is_absolute():
                try:
                    rel = file_path.resolve().relative_to(self._project_root).as_posix()
                except ValueError:
                    rel = file_path.as_posix()
            else:
                rel = file_path.as_posix()
            matches.append({"file": rel, "line": int(line_num), "text": line_text.rstrip("\n")})
        return matches

    def _run_python_search(
        self, abs_root: Path, regex: re.Pattern,
        include: Optional[str], start_time: float,
    ) -> tuple[List[MatchItem], Optional[str]]:
        """Python 回退搜索"""
        matches: List[MatchItem] = []
        aborted = None
        include_norm = include.replace("\\", "/").strip() if include else None

        for current_root, dirs, files in os.walk(abs_root, topdown=True):
            dirs.sort()
            files.sort()
            dirs[:] = [d for d in dirs if d not in ALWAYS_IGNORE]

            for filename in files:
                if filename in ALWAYS_IGNORE:
                    continue
                if (time.monotonic() - start_time) > TIMEOUT_SEC:
                    return matches, "timeout"

                rel_path = (Path(current_root).resolve().relative_to(abs_root) / filename).as_posix()

                # include 过滤
                if include_norm:
                    from fnmatch import fnmatch
                    cleaned = include_norm.lstrip("./")
                    if not fnmatch(rel_path, cleaned) and not fnmatch(filename, include_norm):
                        continue

                display_path = (Path(current_root).resolve().relative_to(self._project_root) / filename).as_posix()
                file_path = Path(current_root) / filename

                try:
                    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                        for line_no, line in enumerate(f, start=1):
                            if regex.search(line):
                                matches.append({
                                    "file": display_path,
                                    "line": line_no,
                                    "text": line.rstrip("\n"),
                                })
                except (OSError, UnicodeError):
                    continue

            if (time.monotonic() - start_time) > TIMEOUT_SEC:
                return matches, "timeout"

        return matches, aborted

    def _sort_by_mtime(self, matches: List[MatchItem]) -> None:
        """按文件修改时间降序排序"""
        cache: Dict[str, float] = {}

        def get_mtime(path: str) -> float:
            if path not in cache:
                try:
                    cache[path] = os.stat(self._project_root / path).st_mtime
                except OSError:
                    cache[path] = 0
            return cache[path]

        matches.sort(key=lambda m: (-get_mtime(m["file"]), m["file"], m["line"]))

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="pattern", type="string",
                          description="正则表达式模式", required=True),
            ToolParameter(name="path", type="string",
                          description="搜索目录", required=False, default="."),
            ToolParameter(name="include", type="string",
                          description="文件过滤 glob 模式，例如 '*.py'", required=False, default=None),
            ToolParameter(name="case_sensitive", type="boolean",
                          description="是否区分大小写", required=False, default=False),
        ]
