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


# --- B3: live mode (DeepSeek qua provider `custom`) ---------------------------
# Không gọi mạng: thay chat model bằng model giả ghi lại prompt và trả usage_metadata.


class FakeChatModel:
    def __init__(self, reply: str = "Bạn tên Bảo Châu.") -> None:
        self.reply = reply
        self.prompts: list[list] = []

    def invoke(self, messages):
        import pytest

        pytest.importorskip("langchain_core")
        from langchain_core.messages import AIMessage

        self.prompts.append(messages)
        return AIMessage(
            content=self.reply,
            usage_metadata={"input_tokens": 111, "output_tokens": 7, "total_tokens": 118},
        )


def _live(agent, fake: FakeChatModel):
    agent.langchain_agent = fake
    return agent


def test_b3_deepseek_env_enables_live_and_force_offline_wins(tmp_path: Path, monkeypatch) -> None:
    import agent_advanced

    # Không import SDK thật (test hạ tầng yêu cầu langchain_openai vẫn lazy): stub build_chat_model.
    built = []
    monkeypatch.setattr(agent_advanced, "build_chat_model", lambda cfg: built.append(cfg) or FakeChatModel())
    monkeypatch.setenv("LAB_FORCE_OFFLINE", "0")
    monkeypatch.setenv("LLM_PROVIDER", "custom")
    monkeypatch.setenv("LLM_MODEL", "deepseek-chat")
    monkeypatch.setenv("CUSTOM_BASE_URL", "https://api.deepseek.com")
    monkeypatch.setenv("CUSTOM_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("LAB_STATE_DIR", str(tmp_path / "state"))
    config = load_config(tmp_path)
    assert config.live_mode and config.model.model_name == "deepseek-chat"

    live = AdvancedAgent(config)
    assert live.langchain_agent is not None
    assert built[0].provider == "custom" and built[0].base_url == "https://api.deepseek.com"
    assert built[0].api_key == "sk-test-not-real"
    # force_offline (benchmark, test core) luôn thắng cấu hình live.
    assert AdvancedAgent(config, force_offline=True).langchain_agent is None


def test_b3_advanced_live_prompt_has_memory_layers_and_uses_provider_usage(tmp_path: Path) -> None:
    from agent_baseline import BaselineAgent

    config = make_config(tmp_path, 0.7)
    advanced = _live(AdvancedAgent(config, force_offline=True), FakeChatModel())
    advanced.reply("u", "train", "Mình tên là Bảo Châu, sống ở Cần Thơ.")
    fake = FakeChatModel()
    fresh = _live(AdvancedAgent(config, force_offline=True), fake)  # instance mới, thread mới
    result = fresh.reply("u", "recall", "Mình tên gì?")

    assert result["mode"] == "live" and result["response"] == "Bạn tên Bảo Châu."
    assert result["prompt_tokens"] == 111  # số provider báo, không phải estimator
    system = fake.prompts[0][0].content
    assert "Bảo Châu" in system and "Cần Thơ" in system  # User.md nằm trong prompt
    assert [m.type for m in fake.prompts[0]] == ["system", "human"]  # thread mới: chỉ câu hỏi

    baseline_fake = FakeChatModel()
    baseline = _live(BaselineAgent(config, force_offline=True), baseline_fake)
    baseline.reply("u", "train", "Mình tên là Bảo Châu.")
    baseline.reply("u", "recall", "Mình tên gì?")
    assert "Bảo Châu" not in str([m.content for m in baseline_fake.prompts[1]])  # Baseline không có User.md
