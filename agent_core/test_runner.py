import ast, re, subprocess, sys
from pathlib import Path
from typing import Dict, List, Any
SKIP_DIRS = {'venv', '.venv', '.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'site-packages'}

def should_skip(path: Path) -> bool:
    """Execute should_skip with validated inputs."""
    return any((part in SKIP_DIRS for part in path.parts))

def generate_smoke_tests(repo_path):
    """Execute generate_smoke_tests with validated inputs."""
    repo = Path(repo_path)
    tests = repo / 'tests'
    tests.mkdir(exist_ok=True)
    smoke = tests / 'test_syntax_smoke.py'
    if not smoke.exists():
        smoke.write_text("import ast\nfrom pathlib import Path\n\nSKIP_DIRS = {'venv', '.venv', '.git', '__pycache__', '.pytest_cache', '.mypy_cache'}\n\ndef test_python_files_parse_successfully():\n    repo = Path(__file__).resolve().parents[1]\n    for p in repo.rglob('*.py'):\n        if any(part in SKIP_DIRS for part in p.parts):\n            continue\n        ast.parse(p.read_text(encoding='utf-8', errors='ignore'))\n", encoding='utf-8')

def syntax_errors(repo_path) -> List[str]:
    """Execute syntax_errors with validated inputs."""
    errors = []
    repo = Path(repo_path)
    for p in repo.rglob('*.py'):
        if should_skip(p):
            continue
        try:
            ast.parse(p.read_text(encoding='utf-8', errors='ignore'))
        except SyntaxError as exc:
            errors.append(f'{p}: {exc}')
    return errors

def classify_test_failure(stdout: str, stderr: str, returncode: int) -> Dict[str, str]:
    """Execute classify_test_failure with validated inputs."""
    text = f'{stdout}\n{stderr}'.lower()
    if returncode == 0:
        return {'failure_category': 'None', 'failure_reason': 'Tests passed successfully.', 'suggested_fix': 'No fix required.'}
    if 'no module named pytest' in text:
        return {'failure_category': 'Missing Dependency', 'failure_reason': 'Pytest is not installed.', 'suggested_fix': 'Run: pip install pytest'}
    if 'modulenotfounderror' in text or 'no module named' in text:
        return {'failure_category': 'Import Error', 'failure_reason': 'A required module could not be imported.', 'suggested_fix': 'Check PYTHONPATH and requirements.txt.'}
    if 'syntaxerror' in text:
        return {'failure_category': 'Syntax Error', 'failure_reason': 'Invalid Python syntax was detected.', 'suggested_fix': 'Open the reported file and fix the syntax error.'}
    if 'assertionerror' in text or 'assert ' in text:
        return {'failure_category': 'Assertion Failure', 'failure_reason': 'A test assertion failed.', 'suggested_fix': 'Compare before/after behavior for the failing function.'}
    if 'timeout' in text or 'timed out' in text:
        return {'failure_category': 'Timeout', 'failure_reason': 'Tests took too long.', 'suggested_fix': 'Check loops, blocking calls, and external services.'}
    return {'failure_category': 'Unknown', 'failure_reason': 'Tests failed, but the pattern was not recognized.', 'suggested_fix': 'Inspect raw stdout and stderr.'}

def extract_pytest_summary(stdout: str, stderr: str) -> Dict[str, Any]:
    """Execute extract_pytest_summary with validated inputs."""
    text = f'{stdout}\n{stderr}'
    counts = {}
    for (key, pattern) in {'passed_count': '(\\d+)\\s+passed', 'failed_count': '(\\d+)\\s+failed', 'error_count': '(\\d+)\\s+error', 'skipped_count': '(\\d+)\\s+skipped', 'warning_count': '(\\d+)\\s+warning'}.items():
        m = re.search(pattern, text, re.I)
        counts[key] = int(m.group(1)) if m else 0
    return counts

def run_tests(repo_path, stage_name='tests', timeout=120, generate_if_missing=True):
    """Execute run_tests with validated inputs."""
    repo = Path(repo_path).resolve()
    tests_dir = repo / 'tests'
    tests_found = tests_dir.exists() and any(tests_dir.rglob('test_*.py'))
    syntax = syntax_errors(repo)
    if syntax:
        diag = classify_test_failure('', '\n'.join(syntax), 1)
        return {'tests_found': tests_found, 'passed': False, 'stdout': '', 'stderr': '\n'.join(syntax), 'returncode': 1, 'python_executable': sys.executable, 'stage': stage_name, **diag, **extract_pytest_summary('', '\n'.join(syntax))}
    if not tests_found and generate_if_missing:
        generate_smoke_tests(repo)
        tests_found = True
    if not tests_found:
        return {'tests_found': False, 'passed': True, 'stdout': 'No tests found. Syntax check passed.', 'stderr': '', 'returncode': 0, 'python_executable': sys.executable, 'stage': stage_name, **classify_test_failure('', '', 0), **extract_pytest_summary('', '')}
    try:
        result = subprocess.run([sys.executable, '-m', 'pytest', 'tests', '-q'], cwd=str(repo), capture_output=True, text=True, timeout=timeout, check=False)
        diag = classify_test_failure(result.stdout, result.stderr, result.returncode)
        return {'tests_found': tests_found, 'passed': result.returncode == 0, 'stdout': result.stdout, 'stderr': result.stderr, 'returncode': result.returncode, 'python_executable': sys.executable, 'stage': stage_name, **diag, **extract_pytest_summary(result.stdout, result.stderr)}
    except subprocess.TimeoutExpired:
        diag = classify_test_failure('', 'Test execution timed out.', 124)
        return {'tests_found': tests_found, 'passed': False, 'stdout': '', 'stderr': 'Test execution timed out.', 'returncode': 124, 'python_executable': sys.executable, 'stage': stage_name, **diag, **extract_pytest_summary('', 'Test execution timed out.')}
