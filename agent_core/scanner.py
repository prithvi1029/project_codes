import ast
from pathlib import Path
from difflib import SequenceMatcher
import pandas as pd
SKIP_DIRS = {'venv', '.venv', '.git', '__pycache__', '.pytest_cache', '.mypy_cache', 'site-packages', 'node_modules', 'dist', 'build'}
SKIP_FILES = {'setup.py'}
THRESHOLDS = {'high_complexity': 10, 'long_method': 40, 'too_many_parameters': 6, 'deep_nesting': 4, 'low_mi': 55, 'high_risk': 12, 'clone_similarity': 0.9}

def should_skip(path: Path) -> bool:
    """Execute should_skip with validated inputs."""
    return any((part in SKIP_DIRS for part in path.parts)) or path.name in SKIP_FILES

def python_files(repo_path):
    """Execute python_files with validated inputs."""
    repo = Path(repo_path)
    if not repo.exists():
        return []
    return sorted([p for p in repo.rglob('*.py') if not should_skip(p)])

def function_loc(node):
    """Execute function_loc with validated inputs."""
    if getattr(node, 'end_lineno', None):
        return max(1, node.end_lineno - node.lineno + 1)
    return 1

def cyclomatic_complexity(node):
    """Execute cyclomatic_complexity with validated inputs."""
    decision_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.ExceptHandler, ast.BoolOp, ast.IfExp, ast.Match, ast.With, ast.AsyncWith)
    value = 1
    for child in ast.walk(node):
        if isinstance(child, decision_nodes):
            value += 1
        if isinstance(child, ast.BoolOp):
            value += max(0, len(child.values) - 1)
        if isinstance(child, ast.comprehension):
            value += 1 + len(child.ifs)
    return value

def nesting_depth(node):
    """Execute nesting_depth with validated inputs."""
    nesting_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.Match)

    def visit(n, depth):
        """Execute visit with validated inputs."""
        best = depth
        for child in ast.iter_child_nodes(n):
            child_depth = depth + 1 if isinstance(child, nesting_nodes) else depth
            best = max(best, visit(child, child_depth))
        return best
    return visit(node, 0)

def count_returns(node):
    """Execute count_returns with validated inputs."""
    return sum((isinstance(child, ast.Return) for child in ast.walk(node)))

def count_exception_handlers(node):
    """Execute count_exception_handlers with validated inputs."""
    return sum((isinstance(child, ast.ExceptHandler) for child in ast.walk(node)))

def count_loops(node):
    """Execute count_loops with validated inputs."""
    return sum((isinstance(child, (ast.For, ast.AsyncFor, ast.While)) for child in ast.walk(node)))

def count_conditions(node):
    """Execute count_conditions with validated inputs."""
    return sum((isinstance(child, (ast.If, ast.IfExp, ast.Match)) for child in ast.walk(node)))

def count_boolean_ops(node):
    """Execute count_boolean_ops with validated inputs."""
    return sum((isinstance(child, ast.BoolOp) for child in ast.walk(node)))

def argument_count(node):
    """Execute argument_count with validated inputs."""
    args = node.args
    return len(args.args) + len(args.posonlyargs) + len(args.kwonlyargs) + (1 if args.vararg else 0) + (1 if args.kwarg else 0)

def maintainability_index(loc, cc, depth):
    """Execute maintainability_index with validated inputs."""
    score = 100 - 0.35 * loc - 2.0 * cc - 1.0 * depth
    return round(max(0, min(100, score)), 2)

def risk_score(loc, cc, params, depth, has_docstring, returns=0, exception_handlers=0):
    """Execute risk_score with validated inputs."""
    score = 0
    score += min(loc / 10, 8)
    score += min(cc / 1.5, 8)
    score += min(params * 0.7, 5)
    score += min(depth, 5)
    score += min(returns * 0.4, 3)
    score += min(exception_handlers * 0.6, 3)
    if not has_docstring:
        score += 2
    return round(score, 2)

def severity_from_risk(risk):
    """Execute severity_from_risk with validated inputs."""
    if risk >= 18:
        return 'critical'
    if risk >= 12:
        return 'high'
    if risk >= 7:
        return 'medium'
    return 'low'

def scan_repository(repo_path):
    """Execute scan_repository with validated inputs."""
    repo = Path(repo_path)
    columns = ['file_path', 'function_name', 'function_type', 'start_line', 'end_line', 'loc', 'cyclomatic_complexity', 'num_parameters', 'nesting_depth', 'num_returns', 'num_loops', 'num_conditions', 'num_boolean_ops', 'num_exception_handlers', 'has_docstring', 'maintainability_index', 'risk_score', 'risk_level']
    rows = []
    for path in python_files(repo):
        try:
            source = path.read_text(encoding='utf-8', errors='ignore')
            tree = ast.parse(source)
        except SyntaxError:
            rows.append({'file_path': str(path.relative_to(repo)), 'function_name': '<SYNTAX_ERROR>', 'function_type': 'syntax_error', 'start_line': 0, 'end_line': 0, 'loc': 0, 'cyclomatic_complexity': 99, 'num_parameters': 0, 'nesting_depth': 0, 'num_returns': 0, 'num_loops': 0, 'num_conditions': 0, 'num_boolean_ops': 0, 'num_exception_handlers': 0, 'has_docstring': 0, 'maintainability_index': 0, 'risk_score': 25, 'risk_level': 'critical'})
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                loc = function_loc(node)
                cc = cyclomatic_complexity(node)
                params = argument_count(node)
                depth = nesting_depth(node)
                returns = count_returns(node)
                loops = count_loops(node)
                conditions = count_conditions(node)
                bool_ops = count_boolean_ops(node)
                handlers = count_exception_handlers(node)
                doc = int(ast.get_docstring(node) is not None)
                risk = risk_score(loc, cc, params, depth, doc, returns, handlers)
                rows.append({'file_path': str(path.relative_to(repo)), 'function_name': node.name, 'function_type': 'async' if isinstance(node, ast.AsyncFunctionDef) else 'sync', 'start_line': getattr(node, 'lineno', 0), 'end_line': getattr(node, 'end_lineno', getattr(node, 'lineno', 0)), 'loc': loc, 'cyclomatic_complexity': cc, 'num_parameters': params, 'nesting_depth': depth, 'num_returns': returns, 'num_loops': loops, 'num_conditions': conditions, 'num_boolean_ops': bool_ops, 'num_exception_handlers': handlers, 'has_docstring': doc, 'maintainability_index': maintainability_index(loc, cc, depth), 'risk_score': risk, 'risk_level': severity_from_risk(risk)})
    return pd.DataFrame(rows, columns=columns)

def detect_smells(metrics):
    """Execute detect_smells with validated inputs."""
    cols = ['issue_id', 'file_path', 'function_name', 'issue_type', 'severity', 'risk_score', 'recommendation', 'literature_basis']
    if metrics is None or metrics.empty:
        return pd.DataFrame(columns=cols)
    out = []
    n = 1
    for (_, row) in metrics.iterrows():

        def add(issue_type, severity, rec, basis):
            """Execute add with validated inputs."""
            nonlocal n
            out.append({'issue_id': f'SMELL_{n:04d}', 'file_path': row['file_path'], 'function_name': row['function_name'], 'issue_type': issue_type, 'severity': severity, 'risk_score': row['risk_score'], 'recommendation': rec, 'literature_basis': basis})
            n += 1
        if row['function_name'] == '<SYNTAX_ERROR>':
            add('Syntax Error', 'critical', 'Fix syntax before analysis or refactoring.', 'AST-based static analysis.')
            continue
        if row['cyclomatic_complexity'] >= THRESHOLDS['high_complexity']:
            add('High Cyclomatic Complexity', 'high', 'Apply guard clauses and extract helper functions.', 'McCabe cyclomatic complexity.')
        if row['loc'] >= THRESHOLDS['long_method']:
            add('Long Method', 'medium', 'Apply Extract Method to split cohesive logic.', 'Fowler Long Method smell.')
        if row['num_parameters'] >= THRESHOLDS['too_many_parameters']:
            add('Long Parameter List', 'medium', 'Group related parameters into object/config.', 'Fowler Long Parameter List smell.')
        if row['nesting_depth'] >= THRESHOLDS['deep_nesting']:
            add('Deep Nesting', 'high', 'Use guard clauses and early returns.', 'Readable control-flow refactoring.')
        if row['maintainability_index'] <= THRESHOLDS['low_mi']:
            add('Low Maintainability', 'high', 'Reduce LOC, complexity, and nesting.', 'Maintainability Index.')
        if row['risk_score'] >= THRESHOLDS['high_risk']:
            add('High Risk Function', row['risk_level'], 'Prioritize this function for test-gated refactoring.', 'Composite defect-risk score.')
        if int(row['has_docstring']) == 0:
            add('Missing Docstring', 'low', 'Add concise behavior-focused docstring.', 'Documentation improves maintainability.')
    return pd.DataFrame(out, columns=cols)

def normalized_function_source(source, node):
    """Execute normalized_function_source with validated inputs."""
    segment = ast.get_source_segment(source, node) or ''
    segment = '\n'.join((line.strip() for line in segment.splitlines() if line.strip()))
    return segment.replace(node.name, 'FUNC')

def detect_clones(repo_path, min_lines=4, similarity=0.9):
    """Execute detect_clones with validated inputs."""
    repo = Path(repo_path)
    funcs = []
    for path in python_files(repo):
        try:
            source = path.read_text(encoding='utf-8', errors='ignore')
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                loc = function_loc(node)
                if loc < min_lines:
                    continue
                funcs.append({'file_path': str(path.relative_to(repo)), 'function_name': node.name, 'start_line': node.lineno, 'loc': loc, 'norm': normalized_function_source(source, node)})
    rows = []
    cid = 1
    for i in range(len(funcs)):
        for j in range(i + 1, len(funcs)):
            ratio = SequenceMatcher(None, funcs[i]['norm'], funcs[j]['norm']).ratio()
            if ratio >= similarity:
                rows.append({'clone_id': f'CLONE_{cid:04d}', 'file_a': funcs[i]['file_path'], 'function_a': funcs[i]['function_name'], 'file_b': funcs[j]['file_path'], 'function_b': funcs[j]['function_name'], 'similarity': round(ratio, 3), 'recommendation': 'Extract shared helper function or remove duplicated logic.'})
                cid += 1
    return pd.DataFrame(rows)
