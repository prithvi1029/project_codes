import ast
from pathlib import Path

def test_project_python_files_parse():
    """Execute test_project_python_files_parse with validated inputs."""
    root = Path(__file__).resolve().parents[1]
    for path in root.rglob('*.py'):
        if any((part in {'.git', 'venv', '.venv', '__pycache__'} for part in path.parts)):
            continue
        ast.parse(path.read_text(encoding='utf-8', errors='ignore'))
