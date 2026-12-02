"""Bonus B3 — so sánh offline vs live (vd. DeepSeek) trên cùng giao thức benchmark.

Chạy từ root repo sau khi điền `.env` (xem `live_support.py`):

    python lab/src/live_compare.py                    # Stress + 3 conversation Standard đầu
    python lab/src/live_compare.py --standard-limit 0 # toàn bộ Standard (nhiều lời gọi hơn)

Log đã xoá key được ghi vào `lab/results/bonus/live-compare.txt`.
Benchmark chính (`benchmark.py`) không đổi và luôn offline.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from benchmark import load_conversations, run_agent_benchmark
from config import load_config
from live_support import USAGE, redact

# Giá giả định (USD / 1M token) cho deepseek-chat — kiểm tra lại trang giá DeepSeek,
# có thể ghi đè bằng LIVE_PRICE_INPUT_PER_M / LIVE_PRICE_OUTPUT_PER_M trong `.env`.
DEFAULT_PRICE_INPUT_PER_M = 0.28
DEFAULT_PRICE_OUTPUT_PER_M = 0.42


class RecordingAgent:
    """Bọc agent để ghi lại câu trả lời ở các thread recall (chỉ để in log)."""

    def __init__(self, agent) -> None:
        self.agent = agent
        self.answers: list[tuple[str, str]] = []

    def reply(self, user_id: str, thread_id: str, message: str):
        result = self.agent.reply(user_id, thread_id, message)
        if "::recall-" in thread_id:
            self.answers.append((message, result["response"]))
        return result

    def __getattr__(self, name):
        return getattr(self.agent, name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standard-limit", type=int, default=3, help="số conversation Standard (0 = tất cả)")
    parser.add_argument("--out", default="lab/results/bonus/live-compare.txt")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    config = load_config(root)
    if not config.live_mode:
        print(
            "Live mode chưa bật. Trong `.env` cần: LAB_FORCE_OFFLINE=0, LLM_PROVIDER=custom, "
            "LLM_MODEL=deepseek-chat, CUSTOM_BASE_URL=https://api.deepseek.com, CUSTOM_API_KEY=...",
            file=sys.stderr,
        )
        return 2
    if not config.model.api_key:
        # Provider `custom` bật live chỉ với base URL; DeepSeek vẫn cần key, nên dừng sớm thay vì nhận 401.
        print("Thiếu API key: điền CUSTOM_API_KEY trong `.env` (key DeepSeek).", file=sys.stderr)
        return 2

    price_in = float(os.getenv("LIVE_PRICE_INPUT_PER_M", DEFAULT_PRICE_INPUT_PER_M))
    price_out = float(os.getenv("LIVE_PRICE_OUTPUT_PER_M", DEFAULT_PRICE_OUTPUT_PER_M))
    standard = load_conversations(root / "lab/raw-data/conversations.json")
    if args.standard_limit > 0:
        standard = standard[: args.standard_limit]
    suites = (
        (f"Standard ({len(standard)} conversation)", standard),
        ("Long-Context Stress", load_conversations(root / "lab/raw-data/advanced_long_context.json")),
    )

    lines = [
        f"Provider: {config.model.provider}  model: {config.model.model_name}  "
        f"base_url: {config.model.base_url}  temperature: {config.model.temperature}",
        f"Compact: threshold={config.compact_threshold_tokens}, keep={config.compact_keep_messages}. "
        f"Giá giả định: ${price_in}/1M input, ${price_out}/1M output.",
        "Prompt tokens: offline = estimator ceil(chars/4); live = input_tokens provider báo về.",
    ]
    answer_lines: list[str] = []
    for title, conversations in suites:
        lines += [
            f"\n## {title}\n",
            "| Agent | Mode | Prompt tokens | Recall | Quality | Compactions | Calls | Output tokens | Cost (USD) | Time (s) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for name, cls in (("Baseline", BaselineAgent), ("Advanced", AdvancedAgent)):
            for mode in ("offline", "live"):
                with tempfile.TemporaryDirectory(prefix=f"day18-live-{name.lower()}-") as tmp:
                    suite_config = replace(config, state_dir=Path(tmp))
                    agent = RecordingAgent(cls(suite_config, force_offline=(mode == "offline")))
                    USAGE.reset()
                    start = time.perf_counter()
                    row = run_agent_benchmark(name, agent, conversations, suite_config)
                    elapsed = time.perf_counter() - start
                cost = (USAGE.input_tokens * price_in + USAGE.output_tokens * price_out) / 1_000_000
                lines.append(
                    f"| {name} | {mode} | {row.prompt_tokens_processed} | {row.recall_score:.3f} | "
                    f"{row.response_quality:.2f} | {row.compactions} | {USAGE.calls} | {USAGE.output_tokens} | "
                    f"{cost:.5f} | {elapsed:.1f} |"
                )
                if mode == "live":
                    answer_lines.append(f"\n### {title} — {name} live: câu trả lời recall")
                    for question, answer in agent.answers:
                        answer_lines.append(f"- Q: {question}\n  A: {answer.replace(chr(10), ' ')}")
                print(lines[-1], flush=True)

    output = redact("\n".join(lines + answer_lines) + "\n", (config.model.api_key,))
    print("\n" + output)
    out_path = root / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(output, encoding="utf-8")
    print(f"Đã ghi log (đã xoá key) vào {out_path.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
