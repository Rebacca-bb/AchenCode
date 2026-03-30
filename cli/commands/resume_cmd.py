""" /resume 命令 — 交互式 session 选择 """

from session.transcript_reader import read_messages
from cli.slash_commands import SlashContext, register
from cli.session_utils import switch_session


def run(context: SlashContext, args: str) -> None:
    if not context.sessions_dir.exists():
        print("\n没有历史 session。\n")
        return

    session_dirs = sorted(
        [d for d in context.sessions_dir.iterdir() if d.is_dir()],
        key=lambda d: d.name,
        reverse=True,
    )

    if not session_dirs:
        print("\n没有历史 session。\n")
        return

    session_dirs = [d for d in session_dirs if d.name != context.session_id]
    if not session_dirs:
        print("\n没有其他历史 session。\n")
        return

    choices = []
    for session_dir in session_dirs:
        jsonl_path = session_dir / "messages.jsonl"
        messages = read_messages(jsonl_path)
        last_msg = ""
        if messages:
            last_msg = messages[-1].content[:40].replace("\n", " ")
            if len(messages[-1].content) > 40:
                last_msg += "..."
        choices.append((session_dir.name, len(messages), last_msg, jsonl_path))

    print(f"\n选择要恢复的 session（最新在前）：")
    for i, (sid, count, last, _) in enumerate(choices):
        print(f"  {i + 1}. {sid}  ({count}条)  最后: {last}")
    print(f"\n输入序号恢复（0 取消）: ", end="", flush=True)

    try:
        choice = input().strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。\n")
        return

    try:
        idx = int(choice) - 1
    except ValueError:
        print("无效输入。\n")
        return

    if idx < 0:
        print("已取消。\n")
        return

    if idx >= len(choices):
        print(f"无效序号，最大为 {len(choices)}。\n")
        return

    session_id, _, _, jsonl_path = choices[idx]
    messages = read_messages(jsonl_path)

    if not messages:
        print(f"\nSession {session_id} 没有消息。\n")
        return

    context.agent.history_manager.rebuild(messages)
    switch_session(context, session_id, jsonl_path)

    print(f"\n已恢复到 session: {session_id}（{len(messages)} 条消息）\n")


register("resume", run, "恢复到历史 session（交互式选择）")
