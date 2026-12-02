"""Fixed test setup: isolate state, disable networking, verify release files."""
from pathlib import Path
import importlib.util
import socket
import sys
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'lab/src'))
spec = importlib.util.spec_from_file_location('release_checker', ROOT / 'lab/tools/check_frozen.py')
release_checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_checker)

def pytest_configure(config):
    report = release_checker.verify(ROOT)
    if report['issues']:
        raise pytest.UsageError('FROZEN mismatch: ' + ', '.join(item['path'] for item in report['issues']))

@pytest.fixture(autouse=True)
def offline_environment(monkeypatch, tmp_path):
    for key in ('LLM_PROVIDER', 'LLM_MODEL', 'LLM_TEMPERATURE', 'JUDGE_PROVIDER', 'JUDGE_MODEL', 'JUDGE_TEMPERATURE', 'COMPACT_THRESHOLD_TOKENS', 'COMPACT_KEEP_MESSAGES', 'PROFILE_CONFIDENCE_THRESHOLD'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('LAB_FORCE_OFFLINE', '1')
    monkeypatch.setenv('LAB_STATE_DIR', str(tmp_path / 'runtime'))
    def blocked(*args, **kwargs):
        raise AssertionError('Core lab tests must not use the network.')
    monkeypatch.setattr(socket, 'create_connection', blocked)
    monkeypatch.setattr(socket.socket, 'connect', blocked)

@pytest.fixture
def config(tmp_path):
    from config import load_config
    result = load_config(tmp_path)
    result.compact_threshold_tokens = 80
    result.compact_keep_messages = 2
    return result
