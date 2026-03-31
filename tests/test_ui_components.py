"""ui/components.py 测试"""

from io import StringIO
from rich.console import Console
from ui.theme import GRUVBOX_DARK
from ui.components import _get_progress_color, render_step_line, render_success, render_failure


def _capture_console():
    buf = StringIO()
    return buf, Console(file=buf, force_terminal=True, legacy_windows=False, theme=GRUVBOX_DARK)


def test_progress_color_thresholds():
    assert _get_progress_color(0.3) == "#b8bb26"
    assert _get_progress_color(0.6) == "#fabd2f"
    assert _get_progress_color(0.9) == "#fb4934"
    assert _get_progress_color(0.49) == "#b8bb26"
    assert _get_progress_color(0.50) == "#fabd2f"
    assert _get_progress_color(0.80) == "#fb4934"


def test_render_step_line():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_step_line(3, 50)
        assert "3" in buf.getvalue() and "50" in buf.getvalue()
    finally:
        comp._get_console = original


def test_render_success():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_success("done")
        assert "done" in buf.getvalue()
    finally:
        comp._get_console = original


def test_render_failure():
    buf, c = _capture_console()
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: c
    try:
        render_failure("error happened")
        assert "error happened" in buf.getvalue()
    finally:
        comp._get_console = original
