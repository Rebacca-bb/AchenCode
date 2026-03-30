""" /rollback 命令 """

from session.transcript_reader import read_messages, format_message_list
from cli.slash_commands import SlashContext, register
from cli.session_utils import switch_to_new_session


def run(context: SlashContext, args: str) -> None:
    messages = read_messages(context.transcript_writer.file_path)
    if not messages:
        print("\n当前 session 没有消息。\n")
        return

    print(f"\n当前 session: {context.session_id} ({len(messages)} 条消息)")
    print(format_message_list(messages))
    print("\n输入行号回退（0 取消）: ", end="", flush=True)

    try:
        choice = input().strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。\n")
        return

    try:
        line_num = int(choice)
    except ValueError:
        print("无效输入。\n")
        return

    if line_num <= 0:
        print("已取消。\n")
        return

    if line_num > len(messages):
        print(f"无效行号，最大为 {len(messages)}。\n")
        return

    selected_messages = messages[:line_num]
    context.agent.history_manager.rebuild(selected_messages)
    new_id = switch_to_new_session(context)

    print(f"\n已回退到第 {line_num} 条消息。新 session: {new_id}\n")


register("rollback", run, "回退到历史消息点，创建新 session")
