import ast
from pathlib import Path
SKIP_DIRS = {'venv', '.venv', '.git', '__pycache__', '.pytest_cache', '.mypy_cache'}

def test_python_files_parse_successfully():
    """Execute test_python_files_parse_successfully with validated inputs."""
    repo = Path(__file__).resolve().parents[1]
    for p in repo.rglob('*.py'):
        if any((part in SKIP_DIRS for part in p.parts)):
            continue
        ast.parse(p.read_text(encoding='utf-8', errors='ignore'))
