""" /compact 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    hm = context.agent.history_manager
    if len(hm) == 0:
        print("\n当前没有消息，无需压缩。\n")
        return

    print("正在生成摘要...")
    success = context.agent.manual_compact()
    if success:
        print(f"压缩完成。当前消息数: {len(hm)}\n")
    else:
        print("压缩失败（摘要生成超时或出错）。\n")


register("compact", run, "手动触发上下文压缩")
