from __future__ import annotations

import json
import tempfile
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config
from memory_store import estimate_tokens


@dataclass
class BenchmarkRow:
    agent_name: str
    agent_tokens_only: int
    prompt_tokens_processed: int
    recall_score: float
    response_quality: float
    memory_growth_bytes: int
    compactions: int


COLUMNS = (
    "Agent",
    "Agent tokens only",
    "Prompt tokens processed",
    "Cross-session recall",
    "Response quality",
    "Memory growth (bytes)",
    "Compactions",
)

# Cụm cho thấy agent thừa nhận không có thông tin.
_MISSING_MARKERS = ("chưa có thông tin", "chưa có đủ thông tin", "không biết")
# Câu trả lời ≤ ngưỡng này được coi là gọn (đúng preference "ngắn gọn" của dataset).
CONCISE_TOKEN_LIMIT = 80


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").casefold()


def load_conversations(path: Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list of conversations")
    return data


def recall_points(answer: str, expected: list[str]) -> float:
    """1 nếu có đủ mọi chuỗi kỳ vọng, 0.5 nếu có một phần, 0 nếu không có hoặc expected rỗng."""

    if not expected:
        return 0
    folded = _norm(answer)
    hits = sum(1 for item in expected if _norm(item) in folded)
    if hits == len(expected):
        return 1
    return 0.5 if hits else 0


def heuristic_quality(answer: str, expected: list[str]) -> float:
    """Quality 0–5 cho chế độ offline (heuristic, không phải đánh giá ngữ nghĩa).

    quality = 3 × recall_points + 1 × [0 < tokens ≤ 80] + 1 × [không có câu "chưa có thông tin"]
    Câu trả lời rỗng = 0.
    """

    if not (answer or "").strip():
        return 0.0
    score = 3 * recall_points(answer, expected)
    if 0 < estimate_tokens(answer) <= CONCISE_TOKEN_LIMIT:
        score += 1
    if not any(marker in _norm(answer) for marker in _MISSING_MARKERS):
        score += 1
    return float(max(0.0, min(5.0, score)))


def run_agent_benchmark(agent_name: str, agent, conversations: list[dict[str, Any]], config) -> BenchmarkRow:
    """Chạy một agent qua toàn bộ suite theo giao thức thống nhất.

    - Mỗi conversation: nạp turns vào thread train riêng, rồi ngay sau đó hỏi từng câu recall,
      mỗi câu một thread mới chưa có message.
    - Agent chỉ nhận `question` (chuỗi); `expected_contains` chỉ dùng để chấm.
    - Token/prompt/compact cộng trên MỌI thread (train + recall).
    - Memory growth = tổng kích thước hồ sơ sau − trước, trên mọi user của suite.
    """

    user_ids = sorted({conv["user_id"] for conv in conversations})
    size_before = {uid: agent.memory_file_size(uid) for uid in user_ids}
    threads: list[str] = []
    recall_scores: list[float] = []
    quality_scores: list[float] = []

    for index, conv in enumerate(conversations):
        conv_id = conv.get("id") or f"conv-{index:02d}"
        user_id = conv["user_id"]
        train_thread = f"{conv_id}::train"
        threads.append(train_thread)
        for turn in conv.get("turns", []):
            agent.reply(user_id, train_thread, turn)

        for q_index, item in enumerate(conv.get("recall_questions", [])):
            recall_thread = f"{conv_id}::recall-{q_index}"
            threads.append(recall_thread)
            answer = agent.reply(user_id, recall_thread, item["question"])["response"]
            expected = list(item.get("expected_contains", []))
            recall_scores.append(recall_points(answer, expected))
            quality_scores.append(heuristic_quality(answer, expected))

    size_after = {uid: agent.memory_file_size(uid) for uid in user_ids}
    return BenchmarkRow(
        agent_name=agent_name,
        agent_tokens_only=sum(agent.token_usage(t) for t in threads),
        prompt_tokens_processed=sum(agent.prompt_token_usage(t) for t in threads),
        recall_score=round(sum(recall_scores) / len(recall_scores), 3) if recall_scores else 0.0,
        response_quality=round(sum(quality_scores) / len(quality_scores), 2) if quality_scores else 0.0,
        memory_growth_bytes=sum(size_after[u] - size_before[u] for u in user_ids),
        compactions=sum(agent.compaction_count(t) for t in threads),
    )


def format_rows(rows: list[BenchmarkRow]) -> str:
    header = "| " + " | ".join(COLUMNS) + " |"
    divider = "|" + "|".join(["---"] + ["---:"] * (len(COLUMNS) - 1)) + "|"
    lines = [header, divider]
    for row in rows:
        lines.append(
            f"| {row.agent_name} | {row.agent_tokens_only} | {row.prompt_tokens_processed} | "
            f"{row.recall_score:.3f} | {row.response_quality:.2f} | {row.memory_growth_bytes} | {row.compactions} |"
        )
    return "\n".join(lines)


def _describe(conversations: list[dict[str, Any]]) -> str:
    turns = sum(len(c.get("turns", [])) for c in conversations)
    recalls = sum(len(c.get("recall_questions", [])) for c in conversations)
    return f"{len(conversations)} conversation, {turns} lượt, {recalls} câu recall"


def run_suite(conversations: list[dict[str, Any]], config) -> list[BenchmarkRow]:
    """Mỗi agent của suite nhận một thư mục state tạm mới, tự xoá khi xong."""

    rows = []
    for name, cls in (("Baseline", BaselineAgent), ("Advanced", AdvancedAgent)):
        with tempfile.TemporaryDirectory(prefix=f"day18-{name.lower()}-") as tmp:
            suite_config = replace(config, state_dir=Path(tmp))
            agent = cls(suite_config, force_offline=True)
            rows.append(run_agent_benchmark(name, agent, conversations, suite_config))
    return rows


def main() -> None:
    config = load_config(Path(__file__).resolve().parents[2])
    data_dir = config.base_dir / "lab/raw-data"
    suites = (
        ("Standard benchmark", data_dir / "conversations.json"),
        ("Long-Context Stress benchmark", data_dir / "advanced_long_context.json"),
    )
    print(
        f"Config: compact_threshold_tokens={config.compact_threshold_tokens}, "
        f"compact_keep_messages={config.compact_keep_messages}, estimator=ceil(chars/4), mode=offline"
    )
    for title, path in suites:
        conversations = load_conversations(path)
        rows = run_suite(conversations, config)
        print(f"\n## {title} ({_describe(conversations)})\n")
        print(format_rows(rows))


if __name__ == "__main__":
    main()
