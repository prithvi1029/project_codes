import logging
import ast, difflib, re, shutil
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime
SKIP_DIRS = {'venv', '.venv', '.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'site-packages', 'node_modules', 'dist', 'build'}

@dataclass
class RefactorStats:
    """RefactorStats component."""
    files_scanned: int = 0
    files_changed: int = 0
    duplicate_imports_removed: int = 0
    trailing_whitespace_removed: int = 0
    docstrings_added: int = 0
    bare_excepts_fixed: int = 0
    print_converted_to_logging: int = 0
    bad_agent_noise_removed: int = 0
    rl_selected_action: str = 'standard_cleanup'

def should_skip(path: Path) -> bool:
    """Execute should_skip with validated inputs."""
    return any((part in SKIP_DIRS for part in path.parts))

def safe_copy_repo(repo_path, output_dir):
    """Execute safe_copy_repo with validated inputs."""
    source = Path(repo_path).resolve()
    target = Path(output_dir).resolve() / 'refactored_repo'
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(*SKIP_DIRS))
    return target

def backup_repo(repo_path, output_dir):
    """Execute backup_repo with validated inputs."""
    source = Path(repo_path).resolve()
    backup_root = Path(output_dir).resolve() / 'backups'
    backup_root.mkdir(parents=True, exist_ok=True)
    target = backup_root / f"{source.name}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(*SKIP_DIRS))
    return target

def normalize_formatting(source: str):
    """Execute normalize_formatting with validated inputs."""
    cleaned = []
    removed = 0
    blank_count = 0
    for line in source.splitlines():
        stripped = line.rstrip()
        removed += int(stripped != line)
        if not stripped:
            blank_count += 1
            if blank_count <= 2:
                cleaned.append('')
            continue
        blank_count = 0
        cleaned.append(stripped)
    return ('\n'.join(cleaned).strip() + '\n', removed)

def remove_duplicate_imports(source: str):
    """Execute remove_duplicate_imports with validated inputs."""
    seen = set()
    out = []
    removed = 0
    for line in source.splitlines():
        s = line.strip()
        if s.startswith('import ') or s.startswith('from '):
            if s in seen:
                removed += 1
                continue
            seen.add(s)
        out.append(line)
    return ('\n'.join(out) + '\n', removed)

def remove_agent_noise(source: str):
    """Execute remove_agent_noise with validated inputs."""
    out = []
    removed = 0
    for line in source.splitlines():
        out.append(line)
    return ('\n'.join(out) + '\n', removed)

def fix_bare_except(source: str):
    """Execute fix_bare_except with validated inputs."""
    return re.subn('except\\s*:', 'except Exception:', source)

def convert_print_to_logging(source: str):
    """Execute convert_print_to_logging with validated inputs."""
    if 'print(' not in source:
        return (source, 0)
    lines = source.splitlines()
    has_logging = any((line.strip() == 'import logging' for line in lines))
    out = []
    converted = 0
    inserted = False
    for line in lines:
        if not has_logging and (not inserted) and (not line.startswith(('from __future__', '#!'))):
            out.append('import logging')
            inserted = True
        stripped = line.lstrip()
        indent = line[:len(line) - len(stripped)]
        if stripped.startswith('print('):
            out.append(indent + 'logging.info(' + stripped[len('print('):])
            converted += 1
        else:
            out.append(line)
    return ('\n'.join(out) + '\n', converted)

class DocstringTransformer(ast.NodeTransformer):
    """DocstringTransformer component."""

    def __init__(self):
        """Execute __init__ with validated inputs."""
        self.added = 0

    def _insert_docstring(self, node, text):
        """Execute _insert_docstring with validated inputs."""
        if ast.get_docstring(node) is None and node.body:
            node.body.insert(0, ast.Expr(value=ast.Constant(value=text)))
            self.added += 1
        return node

    def visit_FunctionDef(self, node):
        """Execute visit_FunctionDef with validated inputs."""
        self.generic_visit(node)
        return self._insert_docstring(node, f'Execute {node.name} with validated inputs.')

    def visit_AsyncFunctionDef(self, node):
        """Execute visit_AsyncFunctionDef with validated inputs."""
        self.generic_visit(node)
        return self._insert_docstring(node, f'Execute async {node.name} with validated inputs.')

    def visit_ClassDef(self, node):
        """Execute visit_ClassDef with validated inputs."""
        self.generic_visit(node)
        return self._insert_docstring(node, f'{node.name} component.')

def add_docstrings_ast(source: str):
    """Execute add_docstrings_ast with validated inputs."""
    try:
        tree = ast.parse(source)
        transformer = DocstringTransformer()
        tree = transformer.visit(tree)
        ast.fix_missing_locations(tree)
        return (ast.unparse(tree) + '\n', transformer.added)
    except Exception:
        return (source, 0)

def unified_diff(before, after, file_path):
    """Execute unified_diff with validated inputs."""
    return '\n'.join(difflib.unified_diff(before.splitlines(), after.splitlines(), fromfile=f'before/{file_path}', tofile=f'after/{file_path}', lineterm=''))

def refactor_source(source: str, aggressive=False, action='standard_cleanup'):
    """Execute refactor_source with validated inputs."""
    stats = RefactorStats()
    stats.rl_selected_action = action
    current = source
    (current, n) = remove_agent_noise(current)
    stats.bad_agent_noise_removed += n
    if action in {'standard_cleanup', 'imports_only', 'full_safe_cleanup', 'aggressive_cleanup'}:
        (current, n) = remove_duplicate_imports(current)
        stats.duplicate_imports_removed += n
    if action in {'standard_cleanup', 'formatting_only', 'full_safe_cleanup', 'aggressive_cleanup'}:
        (current, n) = normalize_formatting(current)
        stats.trailing_whitespace_removed += n
    if action in {'standard_cleanup', 'exception_safety', 'full_safe_cleanup', 'aggressive_cleanup'}:
        (current, n) = fix_bare_except(current)
        stats.bare_excepts_fixed += n
    if aggressive or action == 'aggressive_cleanup':
        (current, n) = convert_print_to_logging(current)
        stats.print_converted_to_logging += n
    if action in {'standard_cleanup', 'docstring_repair', 'full_safe_cleanup', 'aggressive_cleanup'}:
        (current, n) = add_docstrings_ast(current)
        stats.docstrings_added += n
    (current, n) = normalize_formatting(current)
    stats.trailing_whitespace_removed += n
    return (current, stats)

def apply_refactoring(repo_path, output_dir='outputs', safe_copy=True, aggressive=False, action='standard_cleanup'):
    """Execute apply_refactoring with validated inputs."""
    repo = safe_copy_repo(repo_path, output_dir) if safe_copy else Path(repo_path).resolve()
    stats = RefactorStats()
    diffs = []
    stats.rl_selected_action = action
    for path in sorted(repo.rglob('*.py')):
        if should_skip(path):
            continue
        stats.files_scanned += 1
        before = path.read_text(encoding='utf-8', errors='ignore')
        (after, local_stats) = refactor_source(before, aggressive=aggressive, action=action)
        for (key, value) in asdict(local_stats).items():
            if isinstance(value, int):
                setattr(stats, key, getattr(stats, key) + value)
        if before != after:
            path.write_text(after, encoding='utf-8')
            stats.files_changed += 1
            diffs.append({'file_path': str(path.relative_to(repo)), 'diff': unified_diff(before, after, str(path.relative_to(repo)))})
    return {'refactored_repo': str(repo), 'stats': asdict(stats), 'diffs': diffs, 'safe_copy': safe_copy, 'selected_action': action}
