"""TodoWrite 工具 - LLM 自主跟踪任务进度

声明式覆盖：每次提交完整列表，工具负责校验、recap 生成、持久化。
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from tools.base import Tool, ToolResult, ToolParameter

logger = logging.getLogger(__name__)

VALID_STATUSES = {"pending", "in_progress", "completed", "cancelled"}
MAX_TODO_COUNT = 10
MAX_CONTENT_LENGTH = 60

STATUS_SYMBOL = {
    "pending": "[ ]",
    "in_progress": "[>]",
    "completed": "[x]",
    "cancelled": "[~]",
}


class TodoWriteTool(Tool):
    """任务列表管理工具，声明式覆盖更新。"""

    name = "todo_write"
    description = "管理任务列表，跟踪多步任务进度。每次提交完整列表（声明式覆盖）。"

    def __init__(self, project_root: Optional[Path] = None):
        super().__init__(name=self.name, description=self.description, project_root=project_root)
        self._todos: List[Dict[str, str]] = []
        self._summary: str = ""

    def get_parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="summary", type="string",
                          description="任务总体概述", required=True),
            ToolParameter(name="todos", type="array",
                          description=f"完整任务列表（覆盖更新），最多 {MAX_TODO_COUNT} 项",
                          required=True,
                          items={
                              "type": "object",
                              "properties": {
                                  "content": {"type": "string", "description": "任务描述"},
                                  "status": {"type": "string", "enum": sorted(VALID_STATUSES), "description": "任务状态"},
                              },
                              "required": ["content", "status"],
                          }),
        ]


    def run(self, params: Dict[str, Any]) -> ToolResult:
        summary = params.get("summary")
        todos = params.get("todos")

        # 参数校验
        if not summary or not isinstance(summary, str) or not summary.strip():
            return ToolResult(status="error", error="summary 参数不能为空")
        if not isinstance(todos, list):
            return ToolResult(status="error", error="todos 必须是数组")
        if len(todos) > MAX_TODO_COUNT:
            return ToolResult(status="error", error=f"最多 {MAX_TODO_COUNT} 个待办事项，当前 {len(todos)} 个")

        # 校验每个 todo 项
        validated: List[Dict[str, str]] = []
        in_progress_count = 0

        for idx, item in enumerate(todos):
            if not isinstance(item, dict):
                return ToolResult(status="error", error=f"第 {idx} 项必须是对象")

            content = item.get("content")
            status = item.get("status")

            if not content or not isinstance(content, str) or not content.strip():
                return ToolResult(status="error", error=f"第 {idx} 项 content 不能为空")
            content = content.strip()

            if len(content) > MAX_CONTENT_LENGTH:
                return ToolResult(status="error",
                                  error=f"第 {idx} 项 content 超过 {MAX_CONTENT_LENGTH} 字符（当前 {len(content)}）")

            if status not in VALID_STATUSES:
                return ToolResult(status="error",
                                  error=f"第 {idx} 项 status 无效: {status}，可选: {sorted(VALID_STATUSES)}")

            if status == "in_progress":
                in_progress_count += 1

            validated.append({"id": f"t{idx + 1}", "content": content, "status": status})

        if in_progress_count > 1:
            return ToolResult(status="error", error=f"只能有 1 个 in_progress，当前 {in_progress_count} 个")

        # 声明式覆盖
        self._todos = validated
        self._summary = summary.strip()

        # 生成 recap
        recap = self._generate_recap()

        # 全部完成时持久化
        all_done = validated and all(t["status"] in ("completed", "cancelled") for t in validated)
        persisted_path: Optional[str] = None
        if all_done:
            persisted_path = self._persist()

        # 构建响应文本
        text = self._render_text()
        text += f"\n{recap}"
        if persisted_path:
            text += f"\n(已保存到 {persisted_path})"

        return ToolResult(status="success", text=text)

    def has_pending(self) -> bool:
        """是否存在未完成的 todo（供 nag 使用）。"""
        return any(t["status"] in ("pending", "in_progress") for t in self._todos)

    def _generate_recap(self) -> str:
        """生成简洁 recap，用于 context 尾部。"""
        if not self._todos:
            return ""

        stats = {s: sum(1 for t in self._todos if t["status"] == s) for s in VALID_STATUSES}
        done = stats["completed"] + stats["cancelled"]
        total = len(self._todos)
        parts = [f"[{done}/{total}]"]

        in_progress = [t["content"] for t in self._todos if t["status"] == "in_progress"]
        parts.append(f"In progress: {in_progress[0] if in_progress else 'None'}")

        pending = [t["content"] for t in self._todos if t["status"] == "pending"][:3]
        if pending:
            parts.append(f"Pending: {'; '.join(pending)}")

        return ". ".join(parts) + "."

    def _render_text(self) -> str:
        """渲染用户可见的 todo 文本。"""
        if not self._todos:
            return ""

        lines = ["--- TODO ---"]
        for todo in self._todos:
            symbol = STATUS_SYMBOL.get(todo["status"], "[ ]")
            lines.append(f"{symbol} {todo['content']}")
        lines.append("-------------")
        return "\n".join(lines)

    def _persist(self) -> Optional[str]:
        """全部完成时持久化到 markdown 文件。"""
        try:
            if self._project_root is None:
                return None

            now = datetime.now()
            timestamp = now.strftime("%Y%m%d-%H%M%S")
            base_dir = self._project_root / "memory" / "todos"
            base_dir.mkdir(parents=True, exist_ok=True)

            filename = f"todoList-{timestamp}.md"
            filepath = base_dir / filename

            lines = [f"# {self._summary}", ""]

            completed = [t for t in self._todos if t["status"] == "completed"]
            cancelled = [t for t in self._todos if t["status"] == "cancelled"]

            if completed:
                lines.append(f"[{len(completed)}/{len(self._todos)}] Completed:")
                for t in completed:
                    lines.append(f"- {t['content']}")
                lines.append("")

            if cancelled:
                lines.append(f"[{len(cancelled)}/{len(self._todos)}] Cancelled:")
                for t in cancelled:
                    lines.append(f"- ~~{t['content']}~~")
                lines.append("")

            filepath.write_text("\n".join(lines), encoding="utf-8")
            return f"memory/todos/{filename}"
        except Exception as e:
            logger.warning(f"Todo 持久化失败: {e}")
            return None
