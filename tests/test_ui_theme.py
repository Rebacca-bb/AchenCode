"""ui/theme.py 测试"""

from ui.theme import (
    GRUVBOX_DARK, TOOL_BORDER_COLORS, TOOL_ICONS,
    PROGRESS_GREEN, PROGRESS_YELLOW, PROGRESS_RED,
)


def test_theme_has_styles():
    assert "fg" in GRUVBOX_DARK.styles
    assert "bg" in GRUVBOX_DARK.styles
    assert "info" in GRUVBOX_DARK.styles


def test_tool_border_colors_covers_all_tools():
    for tool in ["read_file", "list_files", "edit_file", "write_file",
                  "bash", "glob", "grep", "task", "todo_write", "skill"]:
        assert tool in TOOL_BORDER_COLORS


def test_tool_icons_covers_all_tools():
    for tool in ["read_file", "list_files", "edit_file", "write_file",
                  "bash", "glob", "grep", "task", "todo_write", "skill"]:
        assert tool in TOOL_ICONS


def test_progress_colors():
    assert PROGRESS_GREEN == "#b8bb26"
    assert PROGRESS_YELLOW == "#fabd2f"
    assert PROGRESS_RED == "#fb4934"
