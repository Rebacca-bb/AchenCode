"""ui/console.py 测试"""

from rich.console import Console
from ui.console import get_console


def test_get_console_returns_console():
    c = get_console()
    assert isinstance(c, Console)


def test_get_console_has_theme():
    c = get_console()
    assert c._theme_stack is not None
    assert c._force_terminal is True
