""" /clear 命令 """

from cli.slash_commands import SlashContext, register
from cli.session_utils import switch_to_new_session


def run(context: SlashContext, args: str) -> None:
    context.agent.history_manager.clear()
    new_id = switch_to_new_session(context)
    print(f"\n会话已清空，新 session: {new_id}\n")


register("clear", run, "清空当前会话，创建新 session")
