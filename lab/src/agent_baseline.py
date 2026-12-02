from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from config import LabConfig, load_config
from memory_store import (
    SYSTEM_PROMPT,
    compose_offline_reply,
    estimate_tokens,
    extract_profile_updates,
    merge_facts,
)
from model_provider import build_chat_model


@dataclass
class SessionState:
    messages: list[dict[str, str]] = field(default_factory=list)
    token_usage: int = 0
    prompt_tokens_processed: int = 0


class BaselineAgent:
    """Agent A — chỉ có within-session memory.

    - Lịch sử nằm trong RAM theo khoá (user_id, thread_id); thread mới bắt đầu trắng.
    - Không đọc/ghi `User.md`, không compact: mỗi lượt gửi lại toàn bộ lịch sử thread.
    - Dùng chung bộ trích fact và bộ sinh câu trả lời với Advanced, nên khác biệt
      trong benchmark chỉ đến từ kiến trúc memory.
    """

    def __init__(self, config: LabConfig | None = None, force_offline: bool = False) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.sessions: dict[tuple[str, str], SessionState] = {}
        self.thread_tokens: dict[str, int] = {}
        self.thread_prompt_tokens: dict[str, int] = {}

        # Bonus B3: chỉ dựng chat model khi config bật live mode và không bị ép offline.
        self.langchain_agent = None
        if self.config.live_mode and not force_offline:
            self.langchain_agent = self._maybe_build_langchain_agent()

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        if self.langchain_agent is not None:
            return self._reply_live(thread_id, message, user_id=user_id)
        return self._reply_offline(thread_id, message, user_id=user_id)

    def _reply_live(self, thread_id: str, message: str, user_id: str = "") -> dict[str, Any]:
        """Live: gửi system + toàn bộ lịch sử thread cho LLM (cùng prompt mà offline đo)."""

        from live_support import invoke_chat

        session = self.sessions.setdefault((user_id, thread_id), SessionState())
        session.messages.append({"role": "user", "content": message})
        estimated = estimate_tokens(SYSTEM_PROMPT) + sum(estimate_tokens(m["content"]) for m in session.messages)
        response, reported = invoke_chat(self.langchain_agent, SYSTEM_PROMPT, session.messages)
        session.messages.append({"role": "assistant", "content": response})

        # Ưu tiên số input tokens provider báo về; thiếu thì dùng estimator chung.
        prompt_tokens = reported if reported is not None else estimated
        turn_tokens = estimate_tokens(message) + estimate_tokens(response)
        session.token_usage += turn_tokens
        session.prompt_tokens_processed += prompt_tokens
        self.thread_tokens[thread_id] = self.thread_tokens.get(thread_id, 0) + turn_tokens
        self.thread_prompt_tokens[thread_id] = self.thread_prompt_tokens.get(thread_id, 0) + prompt_tokens
        return {
            "response": response,
            "prompt_tokens": prompt_tokens,
            "estimated_prompt_tokens": estimated,
            "mode": "live",
        }

    def token_usage(self, thread_id: str) -> int:
        return self.thread_tokens.get(thread_id, 0)

    def prompt_token_usage(self, thread_id: str) -> int:
        return self.thread_prompt_tokens.get(thread_id, 0)

    def compaction_count(self, thread_id: str) -> int:
        # Baseline has no compact memory.
        return 0

    def memory_file_size(self, user_id: str) -> int:
        # Baseline has no persistent memory file, so memory growth is always 0.
        return 0

    def _reply_offline(self, thread_id: str, message: str, user_id: str = "") -> dict[str, Any]:
        session = self.sessions.setdefault((user_id, thread_id), SessionState())
        session.messages.append({"role": "user", "content": message})

        # Prompt = system + toàn bộ lịch sử thread (đã gồm user hiện tại đúng một lần).
        prompt_tokens = estimate_tokens(SYSTEM_PROMPT) + sum(
            estimate_tokens(m["content"]) for m in session.messages
        )

        # "Nhớ" chỉ bằng cách đọc lại lịch sử của chính thread này.
        facts: dict[str, str] = {}
        for past in session.messages:
            if past["role"] == "user":
                facts = merge_facts(facts, extract_profile_updates(past["content"]))
        response = compose_offline_reply(facts, message)
        session.messages.append({"role": "assistant", "content": response})

        turn_tokens = estimate_tokens(message) + estimate_tokens(response)
        session.token_usage += turn_tokens
        session.prompt_tokens_processed += prompt_tokens
        self.thread_tokens[thread_id] = self.thread_tokens.get(thread_id, 0) + turn_tokens
        self.thread_prompt_tokens[thread_id] = self.thread_prompt_tokens.get(thread_id, 0) + prompt_tokens
        return {"response": response, "prompt_tokens": prompt_tokens, "mode": "offline"}

    def _maybe_build_langchain_agent(self):
        """Bonus B3: dựng chat model LangChain từ provider config (vd. DeepSeek qua `custom`)."""

        return build_chat_model(self.config.model)
