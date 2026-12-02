from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import LabConfig, load_config
from memory_store import (
    SYSTEM_PROMPT,
    CompactMemoryManager,
    UserProfileStore,
    compose_offline_reply,
    estimate_tokens,
    extract_profile_updates,
)
from model_provider import build_chat_model


@dataclass
class AgentContext:
    user_id: str
    memory_path: str


class AdvancedAgent:
    """Agent B — ba lớp memory.

    1. Within-session: recent messages của thread (trong `CompactMemoryManager`).
    2. Persistent: `User.md` của từng user trên đĩa (`UserProfileStore`).
    3. Compact: lịch sử cũ của thread dài được nén thành summary có độ dài bị chặn.
    """

    def __init__(
        self,
        config: LabConfig | None = None,
        force_offline: bool = False,
        decay_turns: int = 0,
    ) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        # Bonus B2: 0 = tắt decay (hành vi mặc định). >0: fact không được nhắc lại quá N lượt bị xóa.
        self.decay_turns = decay_turns
        self.profile_store = UserProfileStore(self.config.state_dir / "profiles")
        self.compact_memory = CompactMemoryManager(
            threshold_tokens=self.config.compact_threshold_tokens,
            keep_messages=self.config.compact_keep_messages,
        )
        self.thread_tokens: dict[str, int] = {}
        self.thread_prompt_tokens: dict[str, int] = {}
        # thread_id công khai → các khoá nội bộ (user, thread) đã dùng, để đếm compact.
        self._thread_keys: dict[str, set[str]] = {}

        # Live mode là bonus, chưa triển khai: luôn chạy offline.
        self.langchain_agent = None

    @staticmethod
    def _memory_key(user_id: str, thread_id: str) -> str:
        # Tách thread theo user: hai user dùng cùng tên thread không thấy lịch sử của nhau.
        return f"{user_id}\x1f{thread_id}"

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        if self.langchain_agent is not None:  # pragma: no cover - live mode chưa làm
            raise NotImplementedError("live mode is not implemented")
        return self._reply_offline(user_id, thread_id, message)

    def token_usage(self, thread_id: str) -> int:
        return self.thread_tokens.get(thread_id, 0)

    def prompt_token_usage(self, thread_id: str) -> int:
        return self.thread_prompt_tokens.get(thread_id, 0)

    def memory_file_size(self, user_id: str) -> int:
        return self.profile_store.file_size(user_id)

    def compaction_count(self, thread_id: str) -> int:
        return sum(self.compact_memory.compaction_count(key) for key in self._thread_keys.get(thread_id, ()))

    def _reply_offline(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        key = self._memory_key(user_id, thread_id)
        self._thread_keys.setdefault(thread_id, set()).add(key)

        # 1-2. Trích fact ổn định và ghi ngay vào User.md (correction thay fact cũ).
        # Bonus B1: bỏ fact có độ tin cậy dưới ngưỡng (câu ngập ngừng không ghi đè fact thật).
        updates = extract_profile_updates(message, min_confidence=self.config.confidence_threshold)
        self.profile_store.upsert_facts(user_id, updates)
        # Bonus B2: đếm lượt, làm mới các fact vừa nhắc lại, rồi xóa fact quá hạn.
        if self.decay_turns > 0:
            turn = self.profile_store.bump_turn(user_id)
            self.profile_store.touch(user_id, list(updates), turn)
            self.profile_store.decay(user_id, turn, self.decay_turns)

        # 3. Đưa câu user vào memory của thread (có thể kích hoạt compact).
        self.compact_memory.append(key, "user", message)

        # 4. Đo prompt load thực sự cho lượt này.
        prompt_tokens = self._estimate_prompt_context_tokens(user_id, thread_id)

        # 5. Sinh câu trả lời từ hồ sơ bền vững.
        response = self._offline_response(user_id, thread_id, message)

        # 6. Lưu câu trả lời và cộng counter.
        self.compact_memory.append(key, "assistant", response)
        turn_tokens = estimate_tokens(message) + estimate_tokens(response)
        self.thread_tokens[thread_id] = self.thread_tokens.get(thread_id, 0) + turn_tokens
        self.thread_prompt_tokens[thread_id] = self.thread_prompt_tokens.get(thread_id, 0) + prompt_tokens
        return {
            "response": response,
            "prompt_tokens": prompt_tokens,
            "profile_updates": updates,
            "mode": "offline",
        }

    def _estimate_prompt_context_tokens(self, user_id: str, thread_id: str) -> int:
        """Prompt = system + User.md + summary + recent messages (gồm user hiện tại một lần)."""

        context = self.compact_memory.context(self._memory_key(user_id, thread_id))
        total = estimate_tokens(SYSTEM_PROMPT)
        total += estimate_tokens(self.profile_store.read_text(user_id))
        total += estimate_tokens(str(context["summary"]))
        total += sum(estimate_tokens(m["content"]) for m in context["messages"])  # type: ignore[union-attr]
        return total

    def _offline_response(self, user_id: str, thread_id: str, message: str) -> str:
        """Trả lời xác định từ User.md: chỉ đưa giá trị hiện tại của field được hỏi."""

        return compose_offline_reply(self.profile_store.facts(user_id), message)

    def _maybe_build_langchain_agent(self):
        """TUỲ CHỌN (bonus live mode) — chưa triển khai, chỉ chạy offline."""

        raise NotImplementedError
