"""TodoManager 测试"""

import pytest
from tools.builtin.todo_manager import TodoManager


class TestTodoManagerInit:

    def test_initial_state(self):
        manager = TodoManager()
        assert manager.items == []


class TestTodoManagerUpdate:

    def test_add_single_item(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "读取文件", "status": "pending", "activeForm": "读取文件中"}
        ])
        assert len(manager.items) == 1
        assert manager.items[0]["content"] == "读取文件"

    def test_add_multiple_items(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            {"content": "任务B", "status": "pending", "activeForm": "执行任务B中"},
        ])
        assert len(manager.items) == 2

    def test_merge_update_existing(self):
        manager = TodoManager()
        manager.update([
            {"content": "读取文件", "status": "in_progress", "activeForm": "读取文件中"},
        ])
        manager.update([
            {"content": "读取文件", "status": "completed", "activeForm": "读取文件中"},
        ])
        assert len(manager.items) == 1
        assert manager.items[0]["status"] == "completed"

    def test_merge_add_new_keeps_old(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "completed", "activeForm": "执行任务A中"},
        ])
        manager.update([
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
        ])
        assert len(manager.items) == 2
        assert manager.items[0]["status"] == "completed"
        assert manager.items[1]["status"] == "in_progress"

    def test_returns_rendered_text(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
        ])
        assert "[ ]" in result
        assert "任务A" in result


class TestTodoManagerValidation:

    def test_missing_content(self):
        manager = TodoManager()
        result = manager.update([{"status": "pending", "activeForm": "执行中"}])
        assert "content" in result
        assert "错误" in result

    def test_missing_status(self):
        manager = TodoManager()
        result = manager.update([{"content": "任务", "activeForm": "执行中"}])
        assert "status" in result

    def test_missing_active_form(self):
        manager = TodoManager()
        result = manager.update([{"content": "任务", "status": "pending"}])
        assert "activeForm" in result

    def test_invalid_status(self):
        manager = TodoManager()
        result = manager.update([
            {"content": "任务", "status": "invalid", "activeForm": "执行中"}
        ])
        assert "错误" in result

    def test_max_20_items(self):
        manager = TodoManager()
        items = [
            {"content": f"任务{i}", "status": "pending", "activeForm": f"执行任务{i}中"}
            for i in range(21)
        ]
        result = manager.update(items)
        assert "20" in result
        assert len(manager.items) <= 20

    def test_only_one_in_progress(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "in_progress", "activeForm": "执行任务A中"},
        ])
        result = manager.update([
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
        ])
        assert "只能有 1 个" in result or "一个" in result


class TestTodoManagerRender:

    def test_render_all_statuses(self):
        manager = TodoManager()
        manager.update([
            {"content": "待办", "status": "pending", "activeForm": "执行待办中"},
            {"content": "进行中", "status": "in_progress", "activeForm": "正在处理"},
            {"content": "已完成", "status": "completed", "activeForm": "已完成"},
        ])
        text = manager.render()
        assert "[ ]" in text
        assert "[>]" in text
        assert "[x]" in text
        assert "待办" in text
        assert "进行中" in text
        assert "已完成" in text

    def test_render_empty(self):
        manager = TodoManager()
        text = manager.render()
        assert text == ""

    def test_render_completion_count(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务A", "status": "pending", "activeForm": "执行任务A中"},
            {"content": "任务B", "status": "in_progress", "activeForm": "执行任务B中"},
            {"content": "任务C", "status": "completed", "activeForm": "执行任务C中"},
        ])
        text = manager.render()
        assert "1/3" in text


class TestTodoManagerHasPending:

    def test_has_pending_true(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "pending", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is True

    def test_has_pending_in_progress(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "in_progress", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is True

    def test_has_pending_false_when_all_completed(self):
        manager = TodoManager()
        manager.update([
            {"content": "任务", "status": "completed", "activeForm": "执行中"},
        ])
        assert manager.has_pending() is False

    def test_has_pending_false_when_empty(self):
        manager = TodoManager()
        assert manager.has_pending() is False
