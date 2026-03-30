""" /quit 命令 """

import sys
from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    print("\n👋 再见！\n")
    sys.exit(0)


register("quit", run, "退出程序")
register("exit", run, "退出程序")
register("q", run, "退出程序")
