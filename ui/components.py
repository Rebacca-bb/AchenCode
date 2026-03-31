"""UI 渲染组件"""

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.text import Text
from rich.table import Table

from ui.theme import TOOL_BORDER_COLORS, PROGRESS_GREEN, PROGRESS_YELLOW, PROGRESS_RED


def _get_console() -> Console:
    from ui.console import get_console
    return get_console()


def _get_progress_color(pct: float) -> str:
    if pct < 0.5:
        return PROGRESS_GREEN
    elif pct < 0.8:
        return PROGRESS_YELLOW
    return PROGRESS_RED


def render_banner(model: str, provider: str, project: str, session_id: str) -> None:
    console = _get_console()

    logo_lines = [
        "   ___=====--_",
        "  /___====___||  O  O",
        " _.V_V_V_____'---\\      ___W_W_W_W___",
        " \\___________||    \\___/",
        "  `.W_W_W___'---___==--'",
        "   ~~\\___/~~\\__//",
    ]
    logo = Text("\n".join(logo_lines), style="bold success")

    info = Text()
    info.append("  AchenCode ", style="bold fg")
    info.append(f"session:{session_id[:8]}\n", style="dim")
    info.append("  " + provider.upper() + " ", style="bold info")
    info.append(model + "\n", style="fg")
    info.append("  Workspace ", style="dim")
    info.append(project, style="bold success")

    layout = Text("\n").join([logo, info])

    console.print(Panel(layout, border_style="success", padding=(1, 2)))
    console.print()


def render_step_line(step: int, max_steps: int) -> None:
    console = _get_console()
    console.print(f"-- Step {step}/{max_steps} --", style="dim")


def render_tool_panel(tool_name: str, summary: str, duration: float = 0.0) -> None:
    console = _get_console()
    border_color = TOOL_BORDER_COLORS.get(tool_name, "fg")
    console.print(Panel(
        Text(summary, style="fg"),
        border_style=border_color,
        padding=(0, 1),
        expand=False,
    ))


def render_response_panel(markdown_text: str) -> None:
    console = _get_console()
    md = Markdown(markdown_text)
    console.print(Panel(
        md,
        border_style="agent",
        padding=(1, 2),
        expand=False,
    ))
    console.print()


def render_error_panel(tool_name: str, error_msg: str) -> None:
    console = _get_console()
    content = Text()
    content.append(f"x {tool_name} ", style="error")
    content.append("failed\n", style="error")
    content.append(error_msg, style="dim")
    console.print(Panel(
        content,
        border_style="error",
        padding=(0, 1),
        expand=False,
    ))


def render_status_bar(stats: dict) -> None:
    console = _get_console()
    step = stats.get("step", 0)
    max_steps = stats.get("max_steps", 50)
    duration = stats.get("duration", 0.0)
    input_tokens = stats.get("input_tokens", 0)
    output_tokens = stats.get("output_tokens", 0)
    context_pct = stats.get("context_pct", 0.0)

    def fmt_tokens(n: int) -> str:
        if n >= 1000:
            return f"{n / 1000:.1f}k"
        return str(n)

    line1 = Text()
    line1.append("Step ", style="info")
    line1.append(str(step), style="fg")
    line1.append(f"/{max_steps}", style="dim")
    line1.append("                    ", style="dim")
    line1.append(f"{duration:.1f}s", style="info")

    bar_width = 30
    filled = int(bar_width * min(context_pct, 1.0))
    color = _get_progress_color(context_pct)
    bar_text = Text()
    bar_text.append("#" * filled, style=color)
    bar_text.append("-" * (bar_width - filled), style="border")

    line3 = Text()
    line3.append(f"context: {context_pct:.0%}", style="dim")
    line3.append("                ", style="dim")
    line3.append(f"in:{fmt_tokens(input_tokens)} ", style="dim")
    line3.append(f"out:{fmt_tokens(output_tokens)}", style="dim")

    console.print()
    console.print(Panel(
        Text("\n").join([line1, bar_text, line3]),
        border_style="border",
        padding=(0, 1),
        expand=False,
    ))


def render_success(message: str) -> None:
    console = _get_console()
    console.print(f"[success]+[/success] {message}", style="")


def render_failure(message: str) -> None:
    console = _get_console()
    console.print(Panel(message, border_style="error", padding=(0, 1), expand=False))


def render_help_table(entries: list) -> None:
    console = _get_console()
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("command", style="success", min_width=14)
    table.add_column("description", style="fg")
    for name, desc in entries:
        table.add_row(name, desc)
    console.print(Panel(table, title="[bold]Commands[/bold]", border_style="border", expand=False))
    console.print()


def render_status_panel(llm_provider: str, llm_model_id: str, session_id: str,
                         message_count: int, token_estimate: int) -> None:
    console = _get_console()

    def fmt_tokens(n: int) -> str:
        if n >= 1000:
            return f"{n / 1000:.1f}k"
        return str(n)

    content = Text()
    content.append("  LLM:      ", style="dim")
    content.append(f"{llm_provider}/{llm_model_id}\n", style="fg")
    content.append("  Session:  ", style="dim")
    content.append(f"{session_id}\n", style="fg")
    content.append("  Messages: ", style="dim")
    content.append(f"{message_count}\n", style="fg")
    content.append("  Tokens:   ", style="dim")
    content.append(f"~{fmt_tokens(token_estimate)}\n", style="fg")

    console.print(Panel(content, title="[bold]Status[/bold]", border_style="info", expand=False))
    console.print()


def render_skills_table(skills: dict) -> None:
    console = _get_console()
    if not skills:
        console.print("No skills available.", style="dim")
        return
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("name", style="success", min_width=20)
    table.add_column("description", style="fg")
    for name, skill in skills.items():
        table.add_row(name, skill.description)
    console.print(Panel(table, title="[bold]Skills[/bold]", border_style="border", expand=False))
    console.print()
