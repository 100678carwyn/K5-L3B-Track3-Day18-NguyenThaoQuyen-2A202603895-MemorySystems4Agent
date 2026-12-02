"""Run Track 3 Day 18 checks using this repository's root and interpreter."""
from pathlib import Path
import os
import subprocess
import sys
from check_frozen import verify

ROOT = Path(__file__).resolve().parents[2]

def main():
    report = verify(ROOT)
    if report['issues']:
        print('FROZEN FAILED: restore protected files from the trusted release.')
        for item in report['issues']:
            print(item['status'], item['path'])
        return 2
    args = list(sys.argv[1:])
    if '--smoke' in args:
        args.remove('--smoke')
        args = ['lab/tests/test_infrastructure.py', 'lab/tests/test_frozen.py', *args]
    env = os.environ.copy()
    env['LAB_FORCE_OFFLINE'] = '1'
    command = [sys.executable, '-m', 'pytest', '-c', str(ROOT / 'lab/config/pytest.ini'), '--rootdir', str(ROOT), *args]
    return subprocess.run(command, cwd=ROOT, env=env).returncode

if __name__ == '__main__':
    raise SystemExit(main())
