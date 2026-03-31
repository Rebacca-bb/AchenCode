"""UI Demo — 生成终端 UI 截图"""

from io import StringIO
from rich.console import Console
from rich.text import Text

from ui.theme import GRUVBOX_DARK
from ui.components import (
    render_banner,
    render_step_line,
    render_tool_panel,
    render_response_panel,
    render_error_panel,
    render_status_bar,
)


def main():
    buf = StringIO()
    console = Console(
        file=buf,
        force_terminal=True,
        legacy_windows=False,
        theme=GRUVBOX_DARK,
        width=80,
        record=True,
    )

    # 临时替换全局 console
    import ui.components as comp
    original = comp._get_console
    comp._get_console = lambda: console

    try:
        # Banner
        render_banner(
            model="glm-4.7",
            provider="zhipu",
            project="~/AchenCode",
            session_id="20260331_143052_789012",
        )

        # User input
        console.print()
        prompt = Text()
        prompt.append("❯ ", style="user bold")
        prompt.append("帮我修复 base.py 中的 ToolName 枚举问题", style="fg")
        console.print(prompt)

        console.print()

        # Step 1
        render_step_line(1, 50)
        render_tool_panel("read_file", {"file_path": "tools/base.py"}, "tools/base.py → 42 lines, 1.2KB", 0.3)

        # Step 2
        render_step_line(2, 50)
        render_tool_panel("grep", {"pattern": "ToolName"}, '"ToolName" in tools/ → 3 matches', 0.1)

        # Step 3
        render_step_line(3, 50)
        render_tool_panel("edit_file", {"file_path": "tools/base.py"}, "tools/base.py → edited", 0.1)

        # Step 4
        render_step_line(4, 50)
        render_tool_panel("bash", {"command": "pytest tests/ -v"}, "pytest tests/ -v → 12 passed, 0 failed (3.2s)", 3.2)

        # Error example
        render_error_panel("bash", "Permission denied: rm -rf /")

        # Final response
        console.print()
        render_response_panel(
            "已修复 `tools/base.py` 中的 ToolName 问题：\n\n"
            "1. 将 ~~ToolName(str, Enum)~~ 替换为 **ToolName(str)**\n"
            "2. 移除了不再需要的枚举值\n"
            "3. 所有 **12 个测试**通过"
        )

        # Status bar
        render_status_bar({
            "step": 4,
            "max_steps": 50,
            "duration": 8.7,
            "input_tokens": 3200,
            "output_tokens": 1800,
            "context_pct": 0.18,
        })

        # New prompt
        console.print()
        prompt2 = Text()
        prompt2.append("❯ ", style="user bold")
        console.print(prompt2)

    finally:
        comp._get_console = original

    # 导出为 SVG
    svg = console.export_svg(title="AchenCode UI")
    svg_path = "docs/achencode-ui.svg"
    with open(svg_path, "w") as f:
        f.write(svg)
    print(f"SVG exported to {svg_path}")


if __name__ == "__main__":
    main()
