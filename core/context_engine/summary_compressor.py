"""上下文压缩摘要生成器

调用 LLM 生成对话摘要，用于 auto-compact。
"""

import logging
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from core.llm import HelloAgentsLLM
from core.config import Config

logger = logging.getLogger(__name__)


def _serialize_messages_for_summary(messages: List[Dict[str, Any]]) -> str:
    """将消息列表序列化为摘要用的文本"""
    parts = []
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        if isinstance(content, str) and len(content) > 2000:
            content = content[:2000] + "...(truncated)"
        parts.append(f"[{role}] {content}")
    return "\n".join(parts)


def _build_summary_prompt(conversation_text: str) -> List[Dict[str, Any]]:
    """构建摘要请求的 messages"""
    from prompts.agents_prompts.context_summary_prompt import CONTEXT_SUMMARY_PROMPT
    return [
        {"role": "user", "content": f"{CONTEXT_SUMMARY_PROMPT}\n\n---\n\n{conversation_text}"}
    ]


class SummaryCompressor:
    """LLM 摘要生成器"""

    def __init__(self, llm: HelloAgentsLLM, config: Config):
        self._llm = llm
        self._timeout = config.summary_timeout

    def compress(self, messages: List[Dict[str, Any]]) -> Optional[str]:
        """
        生成对话摘要

        Args:
            messages: 历史消息列表（dict 格式）

        Returns:
            摘要字符串，超时或错误返回 None
        """
        if not messages:
            return None

        conversation_text = _serialize_messages_for_summary(messages)
        prompt_messages = _build_summary_prompt(conversation_text)

        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self._llm.invoke, prompt_messages)
                result = future.result(timeout=self._timeout)
                return result if result else None
        except FuturesTimeoutError:
            logger.warning(f"摘要生成超时（{self._timeout}s），跳过压缩")
            return None
        except Exception as e:
            logger.error(f"摘要生成失败: {e}")
            return None
