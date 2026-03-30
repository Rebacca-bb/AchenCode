"""Slash 命令注册表"""

from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass
class SlashEntry:
    """已注册的命令条目"""
    name: str
    handler: Callable
    description: str


SlashHandler = Callable[["SlashContext", str], None]


class SlashContext:
    """命令执行上下文（可变，支持 session 切换）"""

    def __init__(self, agent, config, session_id: str, transcript_writer, sessions_dir):
        self.agent = agent
        self.config = config
        self.session_id = session_id
        self.transcript_writer = transcript_writer
        self.sessions_dir = sessions_dir


_registry: Dict[str, SlashEntry] = {}


def register(name: str, handler: SlashHandler, description: str) -> None:
    """注册一个 slash 命令"""
    _registry[name] = SlashEntry(name=name, handler=handler, description=description)


def dispatch(user_input: str, context: SlashContext) -> bool:
    """分派用户输入到对应的 slash 命令。返回 True 表示已处理。"""
    if not user_input.startswith("/"):
        return False

    parts = user_input.strip().split(None, 1)
    if not parts:
        return False

    cmd_name = parts[0]
    args = parts[1] if len(parts) > 1 else ""

    entry = _registry.get(cmd_name)
    if entry is None:
        return False

    entry.handler(context, args)
    return True


def get_all() -> List[SlashEntry]:
    """获取所有已注册的命令"""
    return list(_registry.values())
