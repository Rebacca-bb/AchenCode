""" /status 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    hm = context.agent.history_manager
    print(f"\n  LLM:     {context.config.llm_provider}/{context.config.llm_model_id}")
    print(f"  Session: {context.session_id}")
    print(f"  Messages:{len(hm)}")
    print(f"  Tokens:  ~{hm.estimate_tokens()}\n")


register("status", run, "显示当前状态（LLM、session、消息数、token）")
