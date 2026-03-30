""" /skills 命令 """

from cli.slash_commands import SlashContext, register


def run(context: SlashContext, args: str) -> None:
    skills = context.agent.skill_loader.get_all_skills()
    if not skills:
        print("\n没有可用的技能。\n")
        return

    print("\n可用技能：")
    for name, skill in skills.items():
        print(f"  {name:<20} {skill.description}")
    print()


register("skills", run, "列出所有可用技能")
