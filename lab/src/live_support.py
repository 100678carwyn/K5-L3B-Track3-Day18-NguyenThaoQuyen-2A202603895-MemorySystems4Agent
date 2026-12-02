"""Bonus B3 — helper cho live mode. Không dùng trong phần bắt buộc (luôn offline).

DeepSeek có API tương thích OpenAI, nên chạy qua provider `custom` có sẵn trong
`model_provider.py` (file bị khoá FROZEN, không sửa). Đặt trong `.env` ở root repo:

    LAB_FORCE_OFFLINE=0
    LLM_PROVIDER=custom
    LLM_MODEL=deepseek-chat
    CUSTOM_BASE_URL=https://api.deepseek.com
    CUSTOM_API_KEY=sk-...

Import LangChain được làm lazy trong hàm để offline không cần cài SDK.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from model_provider import input_tokens_from_usage, message_text


@dataclass
class UsageMeter:
    """Cộng dồn usage provider báo về, để script so sánh tính chi phí."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    missing_usage: int = 0

    def reset(self) -> None:
        self.calls = self.input_tokens = self.output_tokens = self.missing_usage = 0


USAGE = UsageMeter()


def build_memory_system_prompt(system_prompt: str, profile_text: str, summary: str) -> str:
    """System prompt của Advanced: lớp persistent (User.md) + lớp compact (summary)."""

    parts = [system_prompt]
    parts.append("Hồ sơ người dùng (User.md) — chỉ dùng giá trị hiện tại:\n" + (profile_text.strip() or "(trống)"))
    if summary.strip():
        parts.append("Tóm tắt phần hội thoại cũ:\n" + summary.strip())
    parts.append("Nếu hồ sơ và hội thoại không có thông tin được hỏi, trả lời rằng bạn chưa có thông tin.")
    return "\n\n".join(parts)


def to_langchain_messages(system_prompt: str, messages: list[dict[str, str]]) -> list:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    out: list = [SystemMessage(content=system_prompt)]
    for m in messages:
        cls = HumanMessage if m["role"] == "user" else AIMessage
        out.append(cls(content=m["content"]))
    return out


def invoke_chat(model, system_prompt: str, messages: list[dict[str, str]]) -> tuple[str, int | None]:
    """Gọi chat model một lần. Trả (text, input_tokens provider báo hoặc None)."""

    result = model.invoke(to_langchain_messages(system_prompt, messages))
    usage = getattr(result, "usage_metadata", None) or {}
    USAGE.calls += 1
    USAGE.output_tokens += int(usage.get("output_tokens", 0))
    reported = input_tokens_from_usage([result])
    if reported is None:
        USAGE.missing_usage += 1
    else:
        USAGE.input_tokens += reported
    return message_text(result).strip(), reported


_SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)\S+"),
)


def redact(text: str, secrets: tuple[str | None, ...] = ()) -> str:
    """Xoá key khỏi log trước khi lưu/commit."""

    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "***", text)
    return text
