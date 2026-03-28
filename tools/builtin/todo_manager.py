"""TodoManager - 待办事项管理器"""

VALID_STATUSES = {"pending", "in_progress", "completed"}
MAX_ITEMS = 20

STATUS_SYMBOL = {
    "pending": "[ ]",
    "in_progress": "[>]",
    "completed": "[x]",
}


class TodoManager:
    def __init__(self):
        self.items: list[dict] = []

    def update(self, items: list[dict]) -> str:
        """合并更新 todo 列表，返回渲染文本或错误信息"""
        errors = self._validate(items)
        if errors:
            return "错误: " + "; ".join(errors)

        for item in items:
            existing = self._find_by_content(item["content"])
            if existing:
                existing["status"] = item["status"]
                existing["activeForm"] = item["activeForm"]
            else:
                self.items.append({
                    "content": item["content"],
                    "status": item["status"],
                    "activeForm": item["activeForm"],
                })

        return self.render()

    def render(self) -> str:
        """渲染当前 todo 列表为文本"""
        if not self.items:
            return ""

        lines = []
        for item in self.items:
            symbol = STATUS_SYMBOL[item["status"]]
            lines.append(f"{symbol} {item['content']}          <- {item['activeForm']}")

        completed = sum(1 for item in self.items if item["status"] == "completed")
        lines.append(f"完成: {completed}/{len(self.items)}")
        return "\n".join(lines)

    def has_pending(self) -> bool:
        """是否存在未完成的 todo"""
        return any(item["status"] in ("pending", "in_progress") for item in self.items)

    def _validate(self, items: list[dict]) -> list[str]:
        """验证规则，返回错误列表"""
        errors = []
        if len(self.items) + len([i for i in items if not self._find_by_content(i.get("content", ""))]) > MAX_ITEMS:
            errors.append(f"最多 {MAX_ITEMS} 个待办事项")

        in_progress_count = 0
        for item in items:
            if "content" not in item or not item["content"]:
                errors.append("content 为必填字段")
                continue
            if "status" not in item:
                errors.append(f"'{item['content']}' 缺少 status 字段")
                continue
            if item["status"] not in VALID_STATUSES:
                errors.append(f"status 必须是 {VALID_STATUSES}")
                continue
            if "activeForm" not in item or not item["activeForm"]:
                errors.append(f"'{item['content']}' 缺少 activeForm 字段")
                continue
            if item["status"] == "in_progress":
                in_progress_count += 1

        existing_in_progress = sum(
            1 for item in self.items
            if item["status"] == "in_progress"
            and not any(i.get("content") == item["content"] for i in items)
        )
        if in_progress_count + existing_in_progress > 1:
            errors.append("只能有 1 个 in_progress 任务")

        return errors

    def _find_by_content(self, content: str) -> dict | None:
        """按 content 查找已有 todo"""
        for item in self.items:
            if item["content"] == content:
                return item
        return None
