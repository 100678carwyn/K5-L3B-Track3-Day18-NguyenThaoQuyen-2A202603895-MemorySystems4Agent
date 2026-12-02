"""Behavior checks for the offline memory lab. Learners must not edit this file."""
from dataclasses import asdict
from pathlib import Path
import unicodedata
import pytest

from agent_baseline import BaselineAgent
from agent_advanced import AdvancedAgent
from memory_store import UserProfileStore, CompactMemoryManager, estimate_tokens, extract_profile_updates
import benchmark

def norm(text):
    return unicodedata.normalize('NFC', text).casefold()

def response(agent, user, thread, message):
    result = agent.reply(user, thread, message)
    assert isinstance(result, dict) and isinstance(result.get('response'), str)
    return norm(result['response'])

@pytest.mark.cp1
@pytest.mark.parametrize('text', ['', '   ', 'Tiếng Việt', 'long context ' * 100])
def test_estimator_contract(text):
    value = estimate_tokens(text)
    assert type(value) is int and value >= 0
    assert value == estimate_tokens(text)
    assert (value == 0) if not text.strip() else (value > 0)

@pytest.mark.cp1
def test_profile_crud_and_user_isolation(tmp_path):
    store = UserProfileStore(tmp_path / 'profiles')
    assert isinstance(store.read_text('user_a'), str)
    path = store.write_text('user_a', 'Huế và Huế')
    store.write_text('user_b', 'Nha Trang')
    assert Path(path) == store.path_for('user_a')
    assert store.read_text('user_a') == 'Huế và Huế'
    assert store.edit_text('user_a', 'Huế', 'Đà Lạt') is True
    assert store.read_text('user_a') == 'Đà Lạt và Huế'
    assert store.edit_text('user_a', 'không tồn tại', 'x') is False
    assert store.read_text('user_b') == 'Nha Trang'
    assert store.file_size('user_a') == len('Đà Lạt và Huế'.encode('utf-8'))
    assert UserProfileStore(tmp_path / 'profiles').read_text('user_a') == 'Đà Lạt và Huế'

@pytest.mark.cp1
@pytest.mark.parametrize('user', ['../../outside', '..\\outside', 'C:/outside'])
def test_profile_path_containment(tmp_path, user):
    store = UserProfileStore(tmp_path / 'profiles')
    try:
        path = store.path_for(user)
    except ValueError:
        return
    assert Path(path).resolve().is_relative_to(store.root_dir.resolve())

@pytest.mark.cp1
def test_extraction_ignores_questions_and_keeps_stable_fact():
    assert extract_profile_updates('Mình đang ở Huế phải không?') == {}
    facts = extract_profile_updates('Mình đang sống ở Huế.')
    assert isinstance(facts, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in facts.items())
    assert 'huế' in norm(' '.join(facts.values()))

@pytest.mark.cp1
def test_compact_trigger_recent_messages_and_thread_isolation():
    manager = CompactMemoryManager(threshold_tokens=80, keep_messages=2)
    messages = ['Ghi chú alpha ' * 30, 'Ghi chú beta ' * 30, 'gần nhất một', 'gần nhất hai']
    for text in messages:
        manager.append('one', 'user', text)
    ctx = manager.context('one')
    assert isinstance(ctx['summary'], str) and ctx['summary'].strip()
    assert ctx['messages'][-2:] == [{'role': 'user', 'content': text} for text in messages[-2:]]
    assert manager.compaction_count('one') > 0
    assert ctx['compactions'] == manager.compaction_count('one')
    manager.append('two', 'user', 'độc lập')
    assert manager.compaction_count('two') == 0
    assert manager.context('two')['messages'] == [{'role': 'user', 'content': 'độc lập'}]

@pytest.mark.cp1
def test_repeated_compaction_preserves_earlier_stable_fact():
    manager = CompactMemoryManager(threshold_tokens=80, keep_messages=2)
    manager.append('long', 'user', 'Mình tên là Ngọc An.')
    for index in range(20):
        manager.append('long', 'user', ('Bối cảnh kỹ thuật để kiểm tra lịch sử dài. ' * 12) + str(index))
    assert manager.compaction_count('long') >= 2
    assert 'ngọc an' in norm(manager.context('long')['summary'])

@pytest.mark.cp2
def test_baseline_same_thread_and_fresh_thread(config):
    agent = BaselineAgent(config, force_offline=True)
    response(agent, 'person', 'old', 'Mình tên là Lan Anh.')
    assert 'lan anh' in response(agent, 'person', 'old', 'Mình tên gì?')
    assert 'lan anh' not in response(agent, 'person', 'new', 'Mình tên gì?')
    assert agent.memory_file_size('person') == 0
    assert not list(config.state_dir.rglob('User.md'))

@pytest.mark.cp2
def test_baseline_token_counters(config):
    agent = BaselineAgent(config, force_offline=True)
    assert agent.token_usage('thread') == agent.prompt_token_usage('thread') == 0
    reply = agent.reply('person', 'thread', 'Xin chào')
    expected = estimate_tokens('Xin chào') + estimate_tokens(reply['response'])
    assert agent.token_usage('thread') == expected
    previous = agent.prompt_token_usage('thread')
    assert previous >= estimate_tokens('Xin chào')
    agent.reply('person', 'thread', 'Mình thích Python.')
    assert agent.prompt_token_usage('thread') > previous

@pytest.mark.cp3
def test_advanced_recalls_after_instance_restart(config):
    agent = AdvancedAgent(config, force_offline=True)
    response(agent, 'person', 'old', 'Mình tên là Lan Anh. Mình đang sống ở Nha Trang.')
    assert agent.memory_file_size('person') > 0
    restarted = AdvancedAgent(config, force_offline=True)
    answer = response(restarted, 'person', 'new', 'Tên mình và nơi mình đang sống là gì?')
    assert 'lan anh' in answer and 'nha trang' in answer

@pytest.mark.cp3
def test_correction_questions_and_noise(config):
    agent = AdvancedAgent(config, force_offline=True)
    response(agent, 'person', 'learn', 'Mình đang sống ở Đà Nẵng. Mình làm backend engineer.')
    response(agent, 'person', 'learn', 'Mình không còn ở Đà Nẵng, giờ mình chuyển sang sống ở Huế.')
    response(agent, 'person', 'learn', 'Hà Nội chỉ là nơi đi họp, mình không sống ở đó.')
    response(agent, 'person', 'learn', 'Product manager chỉ là câu đùa, nghề của mình vẫn là backend engineer.')
    response(agent, 'person', 'question', 'Mình có sống ở Đà Nẵng không?')
    answer = response(agent, 'person', 'fresh', 'Hiện tại mình đang ở đâu và làm nghề gì?')
    assert 'huế' in answer and 'backend engineer' in answer
    assert 'đà nẵng' not in answer and 'hà nội' not in answer and 'product manager' not in answer

@pytest.mark.cp3
def test_advanced_user_isolation(config):
    agent = AdvancedAgent(config, force_offline=True)
    response(agent, 'a', 'learn_a', 'Mình tên là Lan Anh. Mình ở Huế.')
    response(agent, 'b', 'learn_b', 'Mình tên là Minh Khoa. Mình ở Nha Trang.')
    answer = response(agent, 'a', 'fresh', 'Mình tên gì và ở đâu?')
    assert 'lan anh' in answer and 'huế' in answer
    assert 'minh khoa' not in answer and 'nha trang' not in answer

@pytest.mark.cp3
def test_compact_reduces_prompt_load_on_long_thread(config):
    base = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)
    for idx in range(36):
        text = ('Tin tức kỹ thuật và bối cảnh dài về một hệ thống phần mềm. ' * 10) + str(idx)
        base.reply('reader', 'long', text)
        advanced.reply('reader', 'long', text)
    assert advanced.compaction_count('long') > 0
    assert 0 < advanced.prompt_token_usage('long') < base.prompt_token_usage('long')

@pytest.mark.cp3
def test_advanced_prompt_includes_persistent_profile(config):
    writer = AdvancedAgent(config, force_offline=True)
    profile = 'Hồ sơ bền vững cần tính vào prompt. ' * 30
    writer.profile_store.write_text('person', profile)
    restarted = AdvancedAgent(config, force_offline=True)
    restarted.reply('person', 'fresh', 'Xin chào')
    assert restarted.prompt_token_usage('fresh') >= estimate_tokens(profile)

@pytest.mark.cp3
def test_advanced_conversation_token_accounting(config):
    agent = AdvancedAgent(config, force_offline=True)
    expected = 0
    for message in ('Mình tên là Ngọc An.', 'Mình tên gì?'):
        result = agent.reply('person', 'one', message)
        expected += estimate_tokens(message) + estimate_tokens(result['response'])
        assert agent.token_usage('one') == expected
    assert agent.token_usage('unseen') == agent.prompt_token_usage('unseen') == 0

@pytest.mark.cp4
@pytest.mark.parametrize('answer,expected,score', [
    ('Huế Python', ['Huế', 'Python'], 1),
    ('Huế', ['Huế', 'Python'], .5),
    ('không biết', ['Huế'], 0),
    ('bất kỳ', [], 0),
    (unicodedata.normalize('NFD', 'HUẾ'), ['huế'], 1),
])
def test_recall_scoring(answer, expected, score):
    assert benchmark.recall_points(answer, expected) == score

@pytest.mark.cp4
def test_quality_range():
    for answer in ('', 'không biết', 'Huế Python'):
        value = benchmark.heuristic_quality(answer, ['Huế', 'Python'])
        assert isinstance(value, (int, float)) and 0 <= value <= 5

@pytest.mark.cp4
def test_benchmark_protocol_uses_fresh_recall_and_counts_all_threads(config):
    class SpyAgent:
        def __init__(self):
            self.calls = []
            self.trained = 0
            self.counters = {}
        def reply(self, user_id, thread_id, message):
            assert isinstance(message, str), 'Do not pass expected answers into the agent.'
            self.calls.append((user_id, thread_id, message))
            self.counters[thread_id] = self.counters.get(thread_id, 0) + 1
            if message.startswith('learn'):
                self.trained += 1
            return {'response': 'Huế' if self.trained == 1 else 'Nha Trang'}
        def token_usage(self, thread_id): return self.counters.get(thread_id, 0) * 7
        def prompt_token_usage(self, thread_id): return self.counters.get(thread_id, 0) * 11
        def memory_file_size(self, user_id): return self.trained * 10
        def compaction_count(self, thread_id): return self.counters.get(thread_id, 0)
    conversations = [
        {'id': 'first', 'user_id': 'person', 'turns': ['learn-one'], 'recall_questions': [
            {'question': 'recall-one', 'expected_contains': ['Huế']},
            {'question': 'recall-two', 'expected_contains': ['Huế']}]},
        {'id': 'second', 'user_id': 'person', 'turns': ['learn-two'], 'recall_questions': [
            {'question': 'recall-three', 'expected_contains': ['Nha Trang']}]}]
    agent = SpyAgent()
    row = benchmark.run_agent_benchmark('Spy', agent, conversations, config)
    assert [c[2] for c in agent.calls] == ['learn-one', 'recall-one', 'recall-two', 'learn-two', 'recall-three']
    assert len({c[1] for c in agent.calls}) == 5
    assert row.agent_tokens_only == 35 and row.prompt_tokens_processed == 55
    assert row.recall_score == 1 and row.memory_growth_bytes == 20 and row.compactions == 5
    assert 0 <= row.response_quality <= 5

@pytest.mark.cp4
def test_benchmark_loads_both_datasets_and_formats_columns():
    root = Path(__file__).resolve().parents[3]
    standard = benchmark.load_conversations(root / 'lab/raw-data/conversations.json')
    stress = benchmark.load_conversations(root / 'lab/raw-data/advanced_long_context.json')
    assert len(standard) == 10 and len(stress) == 1
    row = benchmark.BenchmarkRow('Baseline', 10, 20, .5, 3, 0, 0)
    output = benchmark.format_rows([row])
    for label in ('Baseline', 'Agent tokens only', 'Prompt tokens processed', 'Cross-session recall', 'Response quality', 'Memory growth (bytes)', 'Compactions'):
        assert label in output
