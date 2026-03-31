"""Gruvbox Dark 主题定义"""

from rich.theme import Theme

GRUVBOX_DARK = Theme({
    "info": "#83a598",
    "warning": "#fabd2f",
    "error": "#fb4934",
    "success": "#b8bb26",
    "user": "#fbf1c7",
    "agent": "#d3869b",
    "dim": "#665c54",
    "border": "#504945",
    "panel_bg": "#3c3836",
    "bg": "#282828",
    "fg": "#ebdbb2",
})

TOOL_BORDER_COLORS = {
    "read_file": "#458588",
    "list_files": "#458588",
    "edit_file": "#fabd2f",
    "write_file": "#fabd2f",
    "bash": "#83a598",
    "glob": "#83a598",
    "grep": "#83a598",
    "task": "#d3869b",
    "todo_write": "#d3869b",
    "skill": "#d3869b",
}

TOOL_ICONS = {
    "read_file": "\U0001f4d6",
    "list_files": "\U0001f4c1",
    "edit_file": "\u270f\ufe0f",
    "write_file": "\U0001f4dd",
    "bash": "\U0001f4bb",
    "glob": "\U0001f50d",
    "grep": "\U0001f50e",
    "task": "\U0001f4cb",
    "todo_write": "\U0001f4cb",
    "skill": "\U0001f3af",
}

PROGRESS_GREEN = "#b8bb26"
PROGRESS_YELLOW = "#fabd2f"
PROGRESS_RED = "#fb4934"
