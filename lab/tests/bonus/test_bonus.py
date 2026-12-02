"""Test cho phần bonus B1 (confidence threshold) và B2 (memory decay). Không thuộc 4 test cá nhân bắt buộc."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from config import load_config
from memory_store import extract_profile_updates


def make_config(base: Path, threshold: float):
    """Mỗi cấu hình có state_dir riêng trong `base` để before/after không dùng chung hồ sơ."""

    config = load_config(base)
    return replace(
        config,
        state_dir=base / "state",
        confidence_threshold=threshold,
        live_mode=False,
    )


# --- B1: confidence threshold -------------------------------------------------


def test_b1_extraction_before_and_after_threshold() -> None:
    # Câu khẳng định rõ: giữ ở cả hai chế độ.
    assert extract_profile_updates("Mình sống ở Huế.", min_confidence=0.7) == {"location": "Huế"}
    # Câu ngập ngừng: trước khi có ngưỡng (0.0) vẫn trích được; sau khi đặt ngưỡng 0.7 thì bị bỏ.
    assert extract_profile_updates("Chắc mình sống ở Đà Nẵng.") == {"location": "Đà Nẵng"}
    assert extract_profile_updates("Chắc mình sống ở Đà Nẵng.", min_confidence=0.7) == {}


def test_b1_hedged_claim_does_not_overwrite_confident_fact(tmp_path: Path) -> None:
    before = AdvancedAgent(make_config(tmp_path / "before", 0.0), force_offline=True)
    after = AdvancedAgent(make_config(tmp_path / "after", 0.7), force_offline=True)
    for agent in (before, after):
        agent.reply("u", "t1", "Mình sống ở Huế.")
        agent.reply("u", "t1", "Chắc mình sống ở Đà Nẵng.")

    # Trước ngưỡng: câu ngập ngừng ghi đè nơi ở thật. Sau ngưỡng: giữ nguyên Huế.
    assert before.profile_store.facts("u")["location"] == "Đà Nẵng"
    assert after.profile_store.facts("u")["location"] == "Huế"


def test_b1_confident_correction_still_applies_with_threshold(tmp_path: Path) -> None:
    agent = AdvancedAgent(make_config(tmp_path, 0.7), force_offline=True)
    agent.reply("u", "t1", "Mình sống ở Huế.")
    agent.reply("u", "t1", "Mình không còn ở Huế nữa, giờ mình sống ở Đà Nẵng.")
    assert agent.profile_store.facts("u")["location"] == "Đà Nẵng"


# --- B2: memory decay theo số lượt -------------------------------------------


def test_b2_fact_not_reconfirmed_is_removed_after_max_age(tmp_path: Path) -> None:
    agent = AdvancedAgent(make_config(tmp_path, 0.7), force_offline=True, decay_turns=3)
    agent.reply("u", "t", "Mình tên là An.")  # lượt 1: name được gán mốc 1
    for i in range(3):  # lượt 2, 3, 4: tuổi tối đa = 3, chưa vượt
        agent.reply("u", "t", f"Hôm nay trời đẹp {i}.")
    assert agent.profile_store.facts("u")["name"] == "An"

    agent.reply("u", "t", "Hôm nay trời đẹp nữa.")  # lượt 5: tuổi = 4 > 3 → xóa
    assert "name" not in agent.profile_store.facts("u")
    assert "- name:" not in agent.profile_store.read_text("u")


def test_b2_reconfirmed_fact_survives(tmp_path: Path) -> None:
    agent = AdvancedAgent(make_config(tmp_path, 0.7), force_offline=True, decay_turns=3)
    agent.reply("u", "t", "Mình tên là An.")  # lượt 1
    for i in range(3):  # lượt 2, 3, 4
        agent.reply("u", "t", f"Hôm nay trời đẹp {i}.")
    agent.reply("u", "t", "Mình tên là An.")  # lượt 5: nhắc lại → mốc mới = 5
    for i in range(3):  # lượt 6, 7, 8: tuổi tối đa = 3, vẫn còn
        agent.reply("u", "t", f"Hôm nay trời đẹp tiếp {i}.")
    assert agent.profile_store.facts("u")["name"] == "An"

    agent.reply("u", "t", "Hôm nay trời đẹp lần cuối.")  # lượt 9: tuổi = 4 → xóa
    assert "name" not in agent.profile_store.facts("u")


def test_b2_disabled_by_default_keeps_fact_and_writes_no_meta(tmp_path: Path) -> None:
    agent = AdvancedAgent(make_config(tmp_path, 0.7), force_offline=True)  # decay_turns = 0
    agent.reply("u", "t", "Mình tên là An.")
    for i in range(10):
        agent.reply("u", "t", f"Hôm nay trời đẹp {i}.")
    assert agent.profile_store.facts("u")["name"] == "An"
    assert not agent.profile_store.meta_path("u").exists()
