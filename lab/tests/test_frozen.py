"""Exercise the manifest verifier on disposable copies, never the live release."""
import importlib.util
from pathlib import Path
import shutil
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('frozen_for_tests', ROOT / 'lab/tools/check_frozen.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

def test_release_manifest_matches():
    result = checker.verify(ROOT)
    assert result['checked'] == len(checker.LOCKED_PATHS) and not result['issues']

@pytest.mark.parametrize('kind', ['change', 'missing', 'omitted', 'duplicate', 'unsafe', 'malformed'])
def test_tampering_is_detected(tmp_path, kind):
    target = tmp_path / 'release'
    for relative in [*checker.LOCKED_PATHS, 'lab/config/FROZEN.sha256']:
        dest = target / relative; dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, dest)
    manifest = target / 'lab/config/FROZEN.sha256'
    lines = manifest.read_text(encoding='utf-8').splitlines()
    if kind == 'change': (target / checker.LOCKED_PATHS[0]).write_text('changed', encoding='utf-8')
    elif kind == 'missing': (target / checker.LOCKED_PATHS[0]).unlink()
    elif kind == 'omitted': manifest.write_text('\n'.join(lines[1:]) + '\n', encoding='utf-8')
    elif kind == 'duplicate': manifest.write_text('\n'.join(lines + [lines[0]]) + '\n', encoding='utf-8')
    elif kind == 'unsafe': manifest.write_text('\n'.join(lines + ['0'*64 + '  ../outside']) + '\n', encoding='utf-8')
    elif kind == 'malformed': manifest.write_text('not a manifest\n', encoding='utf-8')
    assert checker.verify(target)['issues']
