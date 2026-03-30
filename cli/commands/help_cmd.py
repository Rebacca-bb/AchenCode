""" /help 命令 """

from cli.slash_commands import SlashContext, register, get_all


def run(context: SlashContext, args: str) -> None:
    entries = get_all()
    print("\n可用命令：")
    for entry in entries:
        print(f"  {entry.name:<14} {entry.description}")
    print()


register("help", run, "显示所有可用命令")
