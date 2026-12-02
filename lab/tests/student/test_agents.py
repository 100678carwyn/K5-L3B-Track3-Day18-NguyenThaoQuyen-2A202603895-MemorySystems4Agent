from __future__ import annotations

import unicodedata
from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config
from memory_store import CompactMemoryManager, UserProfileStore, estimate_tokens


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def make_config(tmp_path: Path):
    """Config cô lập: state nằm trong tmp_path, ngưỡng compact nhỏ để compact xảy ra sớm."""

    config = load_config(tmp_path)
    return replace(
        config,
        state_dir=tmp_path / "state",
        compact_threshold_tokens=120,
        compact_keep_messages=2,
        live_mode=False,
    )


def test_user_markdown_read_write_edit(tmp_path: Path) -> None:
    store = UserProfileStore(tmp_path / "profiles")
    assert store.read_text("alice") == ""
    assert store.file_size("alice") == 0

    store.upsert_facts("alice", {"name": "Alice", "location": "Huế"})
    path = store.path_for("alice")
    assert path.name == "User.md" and path.exists()
    assert store.facts("alice") == {"name": "Alice", "location": "Huế"}

    # Correction: giá trị đơn bị thay, không còn giá trị cũ trong file.
    assert store.upsert_facts("alice", {"location": "Đà Nẵng"}) is True
    text = store.read_text("alice")
    assert "- location: Đà Nẵng" in text and "Huế" not in text
    # Ghi lại đúng fact cũ thì không đổi file.
    assert store.upsert_facts("alice", {"location": "Đà Nẵng"}) is False

    # edit_text chỉ thay một lần xuất hiện, trả False khi không tìm thấy.
    store.write_text("bob", "Huế, Huế")
    assert store.edit_text("bob", "Huế", "Vinh") is True
    assert store.read_text("bob") == "Vinh, Huế"
    assert store.edit_text("bob", "Sài Gòn", "x") is False
    assert store.file_size("bob") == len("Vinh, Huế".encode("utf-8"))

    # Ca ngoài dataset: id khác nhau nhưng giống nhau sau khi làm sạch không được dùng chung file,
    # và id nguy hiểm không thoát khỏi root.
    assert store.path_for("a/b") != store.path_for("a_b")
    assert store.path_for("../../etc").resolve().is_relative_to(store.root_dir.resolve())


def test_compact_trigger(tmp_path: Path) -> None:
    manager = CompactMemoryManager(threshold_tokens=60, keep_messages=2)
    manager.append("t", "user", "Mình tên là Bảo Châu.")
    assert manager.compaction_count("t") == 0  # chưa vượt ngưỡng

    long_text = "Bối cảnh dài về pipeline dữ liệu và kiểm thử. " * 8
    for i in range(6):
        manager.append("t", "user", f"{long_text}{i}")

    ctx = manager.context("t")
    assert manager.compaction_count("t") >= 2 and ctx["compactions"] == manager.compaction_count("t")
    # Recent messages được giữ nguyên văn.
    assert [m["content"] for m in ctx["messages"]] == [f"{long_text}4", f"{long_text}5"]
    # Fact cũ sống sót qua nhiều lần compact; summary ngắn hơn phần lịch sử đã thay.
    assert "bảo châu" in _norm(ctx["summary"])
    replaced_tokens = estimate_tokens("Mình tên là Bảo Châu.") + 4 * estimate_tokens(long_text)
    assert estimate_tokens(ctx["summary"]) < replaced_tokens
    # Thread khác không bị ảnh hưởng.
    assert manager.compaction_count("other") == 0


def test_cross_session_recall(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)
    learn = [
        "Mình tên là Bảo Châu. Mình đang sống ở Hải Phòng và làm data engineer.",
        "Mình không còn ở Hải Phòng nữa, giờ chuyển sang sống ở Cần Thơ.",
        "Singapore chỉ là nơi đi họp tuần này thôi.",
    ]
    for message in learn:
        baseline.reply("chau", "learn", message)
        advanced.reply("chau", "learn", message)

    # Instance mới + thread mới: Advanced vẫn nhớ, và chỉ nêu giá trị hiện tại.
    restarted = AdvancedAgent(config, force_offline=True)
    answer = _norm(restarted.reply("chau", "fresh", "Mình tên gì, đang ở đâu và làm nghề gì?")["response"])
    assert "bảo châu" in answer and "cần thơ" in answer and "data engineer" in answer
    assert "hải phòng" not in answer and "singapore" not in answer

    # Baseline quên ở thread mới nhưng nhớ trong thread cũ.
    fresh = _norm(baseline.reply("chau", "fresh", "Mình tên gì?")["response"])
    same = _norm(baseline.reply("chau", "learn", "Mình tên gì?")["response"])
    assert "bảo châu" not in fresh and "bảo châu" in same
    assert advanced.memory_file_size("chau") > 0
    assert len(list(config.state_dir.rglob("User.md"))) == 1  # chỉ Advanced tạo hồ sơ
    assert baseline.memory_file_size("chau") == 0

    # User khác không thấy hồ sơ của "chau".
    other = _norm(restarted.reply("someone_else", "fresh", "Mình tên gì?")["response"])
    assert "bảo châu" not in other


def test_compact_reduces_prompt_load_on_long_thread(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)
    advanced.reply("reader", "long", "Mình tên là Bảo Châu.")
    baseline.reply("reader", "long", "Mình tên là Bảo Châu.")
    for idx in range(30):
        text = ("Ghi chép dài về hệ thống giám sát mô hình và chi phí hạ tầng. " * 6) + str(idx)
        baseline.reply("reader", "long", text)
        advanced.reply("reader", "long", text)

    assert baseline.compaction_count("long") == 0
    assert advanced.compaction_count("long") > 0
    # Prompt load của Advanced ít nhất phải nhỏ hơn một nửa Baseline trên luồng dài này.
    assert 0 < advanced.prompt_token_usage("long") * 2 < baseline.prompt_token_usage("long")
    # Agent tokens (user + assistant) không phụ thuộc kiến trúc memory nhiều: cùng bậc độ lớn.
    assert abs(advanced.token_usage("long") - baseline.token_usage("long")) < 0.1 * baseline.token_usage("long")
    # Sau compact vẫn trả lời được fact từ đầu thread.
    answer = _norm(advanced.reply("reader", "long", "Mình tên gì?")["response"])
    assert "bảo châu" in answer
