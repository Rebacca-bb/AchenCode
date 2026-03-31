"""Rich Console 实例"""

from rich.console import Console
from ui.theme import GRUVBOX_DARK

console = Console(
    theme=GRUVBOX_DARK,
    force_terminal=True,
    legacy_windows=False,
)


def get_console() -> Console:
    """获取全局 Console 实例"""
    return console
