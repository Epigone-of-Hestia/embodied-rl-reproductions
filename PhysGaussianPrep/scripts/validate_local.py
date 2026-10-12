"""Record local test evidence without importing/installing GPU dependencies."""
import ast
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    result = {'utc': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(),
              'scope': 'CPU preparation; official code execution, CUDA compilation and GPU measurements NOT performed',
              'checks': []}
    results = ROOT / 'results'
    results.mkdir(exist_ok=True)
    for folder in ['src', 'scripts', 'tests']:
        for file in sorted((ROOT / folder).glob('*.py')):
            ast.parse(file.read_text(encoding='utf-8'), filename=str(file))
    result['checks'].append({'name': 'python_ast', 'exit': 0})
    bash = shutil.which('bash')
    if os.name == 'nt':
        candidate = Path('C:/Program Files/Git/bin/bash.exe')
        bash = str(candidate) if candidate.exists() else None
    if not bash:
        raise RuntimeError('Bash required for shell syntax validation')
    for file in sorted((ROOT / 'scripts').glob('*.sh')):
        proc = subprocess.run([bash, '-n', file.as_posix()], capture_output=True, text=True)
        result['checks'].append({'name': file.name + ' bash -n', 'exit': proc.returncode, 'stderr': proc.stderr})
    proc = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                          cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                          env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    (results / 'cpu_tests.log').write_text(proc.stdout + proc.stderr, encoding='utf-8')
    result['checks'].append({'name': 'unit_tests', 'exit': proc.returncode})
    result['status'] = 'PASS_CPU_PREPARATION_ONLY' if all(c['exit'] == 0 for c in result['checks']) else 'FAIL'
    (results / 'local_validation.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['status'].startswith('PASS') else 1


if __name__ == '__main__':
    sys.exit(main())

