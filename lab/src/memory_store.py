from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vi_text import find_known_locations, normalize_text, split_sentences

# Schema gợi ý (CHO SẴN): các field mà câu hỏi recall trong `lab/raw-data/` cần tới.
# Không bắt buộc lưu đúng dạng key-value này (lưu câu khẳng định nguyên văn rồi truy xuất
# theo từ khoá cũng được); tách fact thành field có cấu trúc là hướng bonus "Entity extraction".
PROFILE_FIELDS = {
    "name": "Tên",
    "location": "Nơi ở hiện tại",
    "profession": "Nghề nghiệp hiện tại",
    "response_style": "Style trả lời mong muốn",
    "interests": "Mối quan tâm kỹ thuật",
    "favorite_drink": "Đồ uống yêu thích",
    "favorite_food": "Món ăn yêu thích",
    "pet": "Thú cưng",
}

# Field dạng "tập hợp": giá trị mới được gộp với giá trị cũ thay vì ghi đè.
# Các field còn lại là "giá trị đơn": giá trị mới (correction) thay hẳn giá trị cũ.
LIST_FIELDS = ("response_style", "interests")
LIST_SEPARATOR = ", "
MAX_LIST_ITEMS = 6

# Bonus B1 — độ tin cậy của một câu khẳng định. Câu có từ ngập ngừng chỉ đạt CONFIDENCE_HEDGED,
# thấp hơn ngưỡng mặc định 0.7 nên không ghi vào User.md (xem config.confidence_threshold).
CONFIDENCE_CLEAR = 0.9
CONFIDENCE_HEDGED = 0.4
_HEDGE_PHRASES = ("không chắc", "chưa chắc", "có lẽ", "hình như", "hay là", "chắc là", "chắc mình")

# System prompt dùng chung cho cả hai agent, để phép đo prompt load so sánh được.
SYSTEM_PROMPT = "Bạn là trợ lý tiếng Việt. Trả lời ngắn gọn, dùng đúng thông tin về người dùng."


def estimate_tokens(text: str) -> int:
    """Ước lượng token chung cho toàn bộ lab: khoảng 4 ký tự / token, làm tròn lên.

    - Chuỗi rỗng hoặc chỉ có khoảng trắng → 0.
    - Chuỗi có nội dung → số nguyên dương.
    - Không phụ thuộc trạng thái nên cùng input luôn cho cùng kết quả.
    """

    stripped = normalize_text(text)
    if not stripped:
        return 0
    return (len(stripped) + 3) // 4


# ---------------------------------------------------------------------------
# Persistent profile: User.md
# ---------------------------------------------------------------------------

_SAFE_ID = re.compile(r"[^A-Za-z0-9_-]+")
_FACT_LINE = re.compile(r"^- (?P<key>[a-z_]+): (?P<value>.*)$")
PROFILE_HEADER = "# User profile\n\n## Facts\n"


@dataclass
class UserProfileStore:
    """Persistent storage for `User.md` — mỗi user một file `<root>/<slug>/User.md`."""

    root_dir: Path

    def __post_init__(self) -> None:
        self.root_dir = Path(self.root_dir)

    def path_for(self, user_id: str) -> Path:
        """Chuẩn hoá user id thành tên thư mục an toàn.

        - Chỉ giữ [A-Za-z0-9_-]; mọi ký tự khác (`/`, `\\`, `:`, `.`) thành `_`, nên không thể
          tạo `..` hay đường dẫn tuyệt đối.
        - Nếu phải đổi ký tự, thêm 8 ký tự hash của id gốc để hai id khác nhau
          (ví dụ `a/b` và `a_b`) không bao giờ dùng chung file.
        """

        raw = unicodedata.normalize("NFC", str(user_id or "")).strip()
        if not raw:
            raise ValueError("user_id must not be empty")
        slug = _SAFE_ID.sub("_", raw).strip("_") or "user"
        if slug != raw:
            digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
            slug = f"{slug[:48]}-{digest}"
        root = self.root_dir.resolve()
        path = (root / slug / "User.md").resolve()
        if not path.is_relative_to(root):  # phòng thủ thêm một lớp
            raise ValueError(f"unsafe user_id: {user_id!r}")
        return path

    def read_text(self, user_id: str) -> str:
        path = self.path_for(user_id)
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def write_text(self, user_id: str, content: str) -> Path:
        path = self.path_for(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def edit_text(self, user_id: str, search_text: str, replacement: str) -> bool:
        if not search_text:
            return False
        current = self.read_text(user_id)
        if search_text not in current:
            return False
        self.write_text(user_id, current.replace(search_text, replacement, 1))
        return True

    def file_size(self, user_id: str) -> int:
        path = self.path_for(user_id)
        return path.stat().st_size if path.exists() else 0

    # --- helper có cấu trúc trên nền markdown ---------------------------------

    def facts(self, user_id: str) -> dict[str, str]:
        """Đọc các dòng `- key: value` trong User.md thành dict."""

        return parse_profile_facts(self.read_text(user_id))

    def upsert_facts(self, user_id: str, updates: dict[str, str]) -> bool:
        """Ghi fact mới vào User.md; trả True nếu file thay đổi.

        Fact đơn được thay bằng `edit_text` đúng một dòng (correction thay fact cũ);
        field danh sách được gộp. Nội dung khác trong file được giữ nguyên.
        """

        if not updates:
            return False
        current = self.read_text(user_id)
        old_facts = parse_profile_facts(current)
        merged = merge_facts(old_facts, updates)
        changed = False
        text = current if current.strip() else PROFILE_HEADER
        for key, value in merged.items():
            if old_facts.get(key) == value:
                continue
            new_line = f"- {key}: {value}"
            if key in old_facts:
                text = text.replace(f"- {key}: {old_facts[key]}", new_line, 1)
            else:
                if not text.endswith("\n"):
                    text += "\n"
                text += new_line + "\n"
            changed = True
        if changed:
            self.write_text(user_id, text)
        return changed

    # --- Bonus B2: decay theo số lượt, lưu ở file phụ User.meta.json -------------

    def meta_path(self, user_id: str) -> Path:
        return self.path_for(user_id).with_name("User.meta.json")

    def _read_meta(self, user_id: str) -> dict[str, Any]:
        path = self.meta_path(user_id)
        if not path.exists():
            return {"turn": 0, "seen": {}}
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_meta(self, user_id: str, meta: dict[str, Any]) -> None:
        path = self.meta_path(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(meta, ensure_ascii=False, sort_keys=True), encoding="utf-8")

    def bump_turn(self, user_id: str) -> int:
        """Tăng bộ đếm lượt của user (tính theo mọi thread của user) và trả về giá trị mới."""

        meta = self._read_meta(user_id)
        meta["turn"] = int(meta.get("turn", 0)) + 1
        self._write_meta(user_id, meta)
        return meta["turn"]

    def touch(self, user_id: str, keys: list[str], turn: int) -> None:
        """Đánh dấu các fact vừa được nhắc lại ở lượt `turn` (làm mới thời gian sống)."""

        if not keys:
            return
        meta = self._read_meta(user_id)
        for key in keys:
            meta.setdefault("seen", {})[key] = turn
        self._write_meta(user_id, meta)

    def remove_fact(self, user_id: str, key: str) -> bool:
        """Xóa đúng dòng `- key: ...` khỏi User.md; trả True nếu có dòng bị xóa."""

        lines = self.read_text(user_id).splitlines(keepends=True)
        kept = []
        for line in lines:
            match = _FACT_LINE.match(line.strip())
            if match and match.group("key") == key:
                continue
            kept.append(line)
        if len(kept) == len(lines):
            return False
        self.write_text(user_id, "".join(kept))
        return True

    def decay(self, user_id: str, turn: int, max_age: int) -> list[str]:
        """Xóa fact không được nhắc lại quá `max_age` lượt. Fact chưa có mốc thời gian được gán mốc hiện tại
        (không xóa ngay), nên bật decay trên hồ sơ cũ không làm mất fact đột ngột."""

        if max_age <= 0:
            return []
        meta = self._read_meta(user_id)
        seen: dict[str, int] = meta.setdefault("seen", {})
        removed: list[str] = []
        for key in self.facts(user_id):
            last = seen.setdefault(key, turn)
            if turn - last > max_age and self.remove_fact(user_id, key):
                removed.append(key)
                seen.pop(key, None)
        self._write_meta(user_id, meta)
        return removed


def parse_profile_facts(text: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    for line in (text or "").splitlines():
        match = _FACT_LINE.match(line.strip())
        if match and match.group("key") in PROFILE_FIELDS:
            facts[match.group("key")] = match.group("value").strip()
    return facts


def _split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(LIST_SEPARATOR) if item.strip()]


def merge_facts(old: dict[str, str], updates: dict[str, str]) -> dict[str, str]:
    """Gộp fact mới vào fact cũ.

    - Field đơn (tên, nơi ở, nghề…): giá trị mới thay giá trị cũ → correction.
    - Field danh sách (style, mối quan tâm): hợp hai tập, giữ thứ tự, tối đa MAX_LIST_ITEMS.
    """

    merged = dict(old)
    for key, value in updates.items():
        if key in LIST_FIELDS and merged.get(key):
            items = _split_list(merged[key])
            seen = {item.casefold() for item in items}
            for item in _split_list(value):
                if item.casefold() not in seen:
                    items.append(item)
                    seen.add(item.casefold())
            merged[key] = LIST_SEPARATOR.join(items[-MAX_LIST_ITEMS:])
        else:
            merged[key] = value
    return merged


# ---------------------------------------------------------------------------
# Fact extraction (heuristic, deterministic)
# ---------------------------------------------------------------------------

_QUESTION_PATTERNS = (
    "là gì", "là ai", "ở đâu", "thế nào", "như thế nào", "bao nhiêu", "phải không",
    "có biết", "con gì", "nghề gì", "làm gì",
)
_REQUEST_PREFIXES = ("nhắc lại", "tóm tắt", "hãy nhắc", "bạn có thể nhắc", "bạn thử nhớ lại")

# Mệnh đề chứa các dấu hiệu này là nhiễu: không được ghi đè fact thật.
_NOISE_MARKERS = (
    "chỉ là", "đùa", "đi họp", "bay ra họp", "ví dụ cũ", "đừng", "giả sử", "nếu",
)
# Mệnh đề chứa các dấu hiệu này nói về giá trị cũ / bị phủ định.
_NEGATION_MARKERS = (
    "không còn", "không phải", "không sống", "không ở", "không làm", "lúc đầu",
    "trước đó", "trước đây", "đã từng", "từng là",
)
_CLAUSE_SPLIT = re.compile(r"\s*[,;:]\s*|\s+(?:nhưng|chứ|dù|vì)\s+", re.IGNORECASE)
_LOCATION_PREFIX = re.compile(r"(?:\bở|\btại|\bsang|\blà|\bvề)\s*$", re.IGNORECASE)

_NAME_PATTERN = re.compile(
    r"\btên(?:\s+(?:của\s+)?mình)?\s+là\s+(?P<v>[^.,!?;:]+?)(?=\s+(?:và|nhưng|hiện)\b|[.,!?;:]|$)",
    re.IGNORECASE,
)
_PROFESSION_PATTERN = re.compile(
    r"\b(?P<v>[A-Za-z][A-Za-z0-9+.-]*\s+(?:engineer|manager|developer|scientist|designer|analyst|researcher))\b",
    re.IGNORECASE,
)
_DRINK_PATTERN = re.compile(r"đồ uống yêu thích(?:\s+của\s+mình)?\s+là\s+(?P<v>[^.,!?;]+)", re.IGNORECASE)
_FOOD_PATTERN = re.compile(r"món ăn yêu thích(?:\s+của\s+mình)?\s+là\s+(?P<v>[^.,!?;]+)", re.IGNORECASE)
_PET_PATTERN = re.compile(r"\bnuôi\s+(?:một\s+)?(?:bé\s+|con\s+)?(?P<v>[^.,!?;]+)", re.IGNORECASE)
_INTEREST_PATTERN = re.compile(r"\b(?:thích|quan tâm(?:\s+nhiều)?\s+(?:đến|tới))\s+(?P<v>[^.!?;]+)", re.IGNORECASE)
_TECH_KEYWORD = re.compile(r"\b(?:python|ai|ml|mlops|llm|rag|agent|benchmark|memory|data)\b", re.IGNORECASE)
_STYLE_TRIGGER = re.compile(r"trả lời|style|giải thích", re.IGNORECASE)
_BULLET_COUNT = re.compile(r"(\d+)\s*bullet", re.IGNORECASE)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").casefold()


def is_question(sentence: str) -> bool:
    """Câu hỏi hoặc yêu cầu nhắc lại: không bao giờ được lưu thành fact."""

    folded = _fold(sentence).strip()
    if not folded:
        return False
    if folded.endswith("?"):
        return True
    if folded.startswith(_REQUEST_PREFIXES):
        return True
    return any(pattern in folded for pattern in _QUESTION_PATTERNS)


def _clauses(sentence: str) -> list[str]:
    return [part for part in _CLAUSE_SPLIT.split(sentence) if part and part.strip()]


def _clause_is_reliable(clause: str) -> bool:
    folded = _fold(clause)
    return not any(marker in folded for marker in _NOISE_MARKERS + _NEGATION_MARKERS)


def _extract_location(sentence: str) -> str | None:
    found = None
    for clause in _clauses(sentence):
        if not _clause_is_reliable(clause):
            continue
        clause_text = normalize_text(clause)
        for name, start in find_known_locations(clause_text):
            if _LOCATION_PREFIX.search(clause_text[:start]):
                found = name  # câu có nhiều địa danh hợp lệ → lấy cái sau cùng
    return found


def _extract_profession(sentence: str) -> str | None:
    found = None
    for clause in _clauses(sentence):
        if not _clause_is_reliable(clause):
            continue
        for match in _PROFESSION_PATTERN.finditer(clause):
            found = match.group("v").strip()
    return found


def _extract_name(sentence: str) -> str | None:
    for clause in _clauses(sentence):
        if not _clause_is_reliable(clause):
            continue
        match = _NAME_PATTERN.search(clause)
        if match:
            return match.group("v").strip()
    match = _NAME_PATTERN.search(sentence)  # tên thường đứng trước dấu phẩy
    if match and not any(m in _fold(sentence[: match.start()]) for m in _NOISE_MARKERS):
        return match.group("v").strip()
    return None


def _extract_style(sentence: str) -> str | None:
    if not _STYLE_TRIGGER.search(sentence):
        return None
    folded = _fold(sentence)
    features: list[str] = []
    if "ngắn gọn" in folded or re.search(r"\bngắn\b|\bgọn\b", folded):
        features.append("ngắn gọn")
    bullet = _BULLET_COUNT.search(sentence)
    if bullet:
        features.append(f"{bullet.group(1)} bullet")
    elif "bullet" in folded:
        features.append("bullet")
    if "ví dụ thực tế" in folded or "ví dụ thực chiến" in folded:
        features.append("có ví dụ thực tế")
    if "trade-off" in folded:
        features.append("nhấn trade-off")
    return LIST_SEPARATOR.join(features) or None


def _extract_interests(sentence: str) -> str | None:
    match = _INTEREST_PATTERN.search(sentence)
    if not match:
        return None
    items = re.split(r",|\s+và\s+", match.group("v"))
    keep = []
    for item in items:
        item = item.strip()
        if item and _TECH_KEYWORD.search(item) and not _fold(item).startswith("cách"):
            keep.append(item)
    return LIST_SEPARATOR.join(keep) or None


def _first_value(pattern: re.Pattern[str], sentence: str) -> str | None:
    match = pattern.search(sentence)
    return match.group("v").strip() if match else None


def sentence_confidence(sentence: str) -> float:
    """Bonus B1: câu có từ ngập ngừng được độ tin cậy thấp, câu khẳng định rõ được cao."""

    folded = _fold(sentence)
    if any(phrase in folded for phrase in _HEDGE_PHRASES):
        return CONFIDENCE_HEDGED
    return CONFIDENCE_CLEAR


def extract_profile_updates(message: str, min_confidence: float = 0.0) -> dict[str, str]:
    """Chuyển câu của user thành fact ổn định theo `PROFILE_FIELDS`.

    1. Tách câu, bỏ câu hỏi / yêu cầu nhắc lại.
    2. Tách mệnh đề theo dấu phẩy và các liên từ (nhưng, chứ, dù, còn, vì).
    3. Mệnh đề có dấu hiệu nhiễu ("chỉ là", "đùa", "đi họp"…) hoặc phủ định/quá khứ
       ("không còn", "lúc đầu", "trước đó"…) không được dùng cho tên/nơi ở/nghề.
    4. Trong một tin nhắn, fact xuất hiện sau thắng fact trước (correction).
    5. (Bonus B1) Chỉ giữ fact có `sentence_confidence >= min_confidence`. Mặc định 0.0 giữ
       nguyên hành vi cũ; Advanced truyền `config.confidence_threshold`.
    """

    updates: dict[str, str] = {}
    for sentence in split_sentences(message):
        if is_question(sentence):
            continue
        if sentence_confidence(sentence) < min_confidence:
            continue
        candidates = {
            "name": _extract_name(sentence),
            "location": _extract_location(sentence),
            "profession": _extract_profession(sentence),
            "response_style": _extract_style(sentence),
            "interests": _extract_interests(sentence),
            "favorite_drink": _first_value(_DRINK_PATTERN, sentence),
            "favorite_food": _first_value(_FOOD_PATTERN, sentence),
            "pet": _first_value(_PET_PATTERN, sentence),
        }
        found = {key: value for key, value in candidates.items() if value}
        updates = merge_facts(updates, found)
    return updates


# ---------------------------------------------------------------------------
# Offline answer generation (dùng chung cho Baseline và Advanced)
# ---------------------------------------------------------------------------

_FIELD_QUERY_KEYWORDS = {
    "name": ("tên", "là ai"),
    "location": ("ở đâu", "nơi ở", "đang ở", "còn ở", "sống"),
    "profession": ("nghề", "làm gì"),
    "response_style": ("style", "kiểu trả lời", "trả lời như"),
    "interests": ("quan tâm", "là ai"),
    "favorite_drink": ("đồ uống", "uống gì"),
    "favorite_food": ("món ăn", "ăn gì"),
    "pet": ("nuôi", "thú cưng", "con gì"),
}


def requested_fields(message: str) -> list[str]:
    folded = _fold(message)
    return [field_name for field_name, words in _FIELD_QUERY_KEYWORDS.items() if any(w in folded for w in words)]


def compose_offline_reply(facts: dict[str, str], message: str) -> str:
    """Câu trả lời xác định từ một bộ fact.

    - Câu hỏi/yêu cầu nhắc lại → liệt kê đúng các field được hỏi (chỉ giá trị hiện tại).
    - Câu khẳng định → xác nhận ngắn.
    """

    asking = any(is_question(s) for s in split_sentences(message)) or "nhắc lại" in _fold(message)
    fields = requested_fields(message) if asking else []
    if not fields:
        return "Đã ghi nhận." if not asking else "Mình chưa có đủ thông tin để trả lời câu này."
    lines = []
    for field_name in fields:
        label = PROFILE_FIELDS[field_name]
        value = facts.get(field_name)
        lines.append(f"- {label}: {value}" if value else f"- {label}: chưa có thông tin")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Compact memory
# ---------------------------------------------------------------------------

NOTE_CHARS = 80


def _note(message: dict[str, str]) -> str:
    content = normalize_text(message.get("content", ""))
    first = split_sentences(content)[0] if content else ""
    if len(first) > NOTE_CHARS:
        first = first[:NOTE_CHARS].rstrip() + "…"
    return f"{message.get('role', 'user')}: {first}"


def render_summary(facts: dict[str, str], notes: list[str]) -> str:
    parts = []
    if facts:
        parts.append("Fact đã biết: " + "; ".join(f"{PROFILE_FIELDS[k]}={v}" for k, v in facts.items()))
    if notes:
        parts.append("Diễn biến cũ:\n" + "\n".join(f"- {n}" for n in notes))
    return "\n".join(parts)


def summarize_messages(messages: list[dict[str, str]], max_items: int = 6) -> str:
    """Summary heuristic có độ dài bị chặn.

    - Fact ổn định trích từ các message user được giữ hết (đã gộp correction).
    - Chỉ giữ `max_items` ghi chú gần nhất, mỗi ghi chú là câu đầu ≤ 80 ký tự.
    Nhờ vậy summary không phình theo độ dài lịch sử, khác với việc dán lại văn bản cũ.
    """

    facts: dict[str, str] = {}
    for message in messages:
        if message.get("role") == "user":
            facts = merge_facts(facts, extract_profile_updates(message.get("content", "")))
    notes = [_note(m) for m in messages if m.get("role") == "user"][-max_items:]
    return render_summary(facts, notes)


@dataclass
class CompactMemoryManager:
    """Compact memory cho thread dài.

    - Giữ nguyên `keep_messages` message gần nhất.
    - Khi tổng token (summary + messages) vượt `threshold_tokens` và có message cũ hơn phần recent,
      chuyển phần cũ vào summary; summary mới kế thừa fact + ghi chú của summary trước.
    - Mỗi thread có state và counter riêng.
    """

    threshold_tokens: int
    keep_messages: int
    state: dict[str, dict[str, object]] = field(default_factory=dict)
    max_notes: int = 6

    def _thread(self, thread_id: str) -> dict[str, object]:
        if thread_id not in self.state:
            self.state[thread_id] = {
                "messages": [],
                "summary": "",
                "compactions": 0,
                "_facts": {},
                "_notes": [],
            }
        return self.state[thread_id]

    def context_tokens(self, thread_id: str) -> int:
        thread = self._thread(thread_id)
        total = estimate_tokens(str(thread["summary"]))
        for message in thread["messages"]:  # type: ignore[union-attr]
            total += estimate_tokens(message["content"])
        return total

    def append(self, thread_id: str, role: str, content: str) -> None:
        thread = self._thread(thread_id)
        thread["messages"].append({"role": role, "content": content})  # type: ignore[union-attr]
        if self.context_tokens(thread_id) > self.threshold_tokens:
            self._compact(thread_id)

    def _compact(self, thread_id: str) -> None:
        thread = self._thread(thread_id)
        messages: list[dict[str, str]] = thread["messages"]  # type: ignore[assignment]
        keep = max(0, self.keep_messages)
        if len(messages) <= keep:
            return  # không có lịch sử cũ để nén → không tăng counter
        older, recent = messages[: len(messages) - keep], messages[len(messages) - keep :]
        facts: dict[str, str] = thread["_facts"]  # type: ignore[assignment]
        notes: list[str] = thread["_notes"]  # type: ignore[assignment]
        for message in older:
            if message["role"] == "user":
                facts = merge_facts(facts, extract_profile_updates(message["content"]))
                notes.append(_note(message))
        thread["_facts"] = facts
        thread["_notes"] = notes[-self.max_notes :]
        thread["summary"] = render_summary(facts, thread["_notes"])  # type: ignore[arg-type]
        thread["messages"] = list(recent)
        thread["compactions"] = int(thread["compactions"]) + 1

    def context(self, thread_id: str) -> dict[str, object]:
        thread = self._thread(thread_id)
        return {
            "messages": [dict(m) for m in thread["messages"]],  # type: ignore[union-attr]
            "summary": str(thread["summary"]),
            "compactions": int(thread["compactions"]),
        }

    def compaction_count(self, thread_id: str) -> int:
        thread = self.state.get(thread_id)
        return int(thread["compactions"]) if thread else 0
