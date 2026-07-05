import json
from pathlib import Path
import pandas as pd

def clamp(value, low=0, high=100):
    """Execute clamp with validated inputs."""
    return max(low, min(high, value))

def safe_len(obj):
    """Execute safe_len with validated inputs."""
    if obj is None:
        return 0
    if hasattr(obj, 'empty'):
        return 0 if obj.empty else len(obj)
    return len(obj)

def safe_mean(df, col, default=0.0):
    """Execute safe_mean with validated inputs."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty or (col not in df.columns):
        return default
    return float(df[col].fillna(0).mean())

def quality_score(metrics, issues, clones, tests):
    """Execute quality_score with validated inputs."""
    avg_risk = safe_mean(metrics, 'risk_score', 0.0)
    avg_mi = safe_mean(metrics, 'maintainability_index', 80.0)
    issue_count = safe_len(issues)
    clone_count = safe_len(clones)
    test_penalty = 0 if tests and tests.get('passed', False) else 20
    score = 100 - min(2.0 * avg_risk, 35) - min(1.5 * issue_count, 35) - min(4.0 * clone_count, 20) - test_penalty + max(0, avg_mi - 70) * 0.15
    return int(clamp(round(score), 0, 100))

def summarize(metrics, issues, clones, tests):
    """Execute summarize with validated inputs."""
    return {'functions': 0 if metrics is None or metrics.empty else int(len(metrics)), 'issues': safe_len(issues), 'clones': safe_len(clones), 'avg_risk_factor': round(safe_mean(metrics, 'risk_score', 0.0), 3), 'average_mi': round(safe_mean(metrics, 'maintainability_index', 100.0), 3), 'tests_passed': bool(tests.get('passed', False)) if tests else False, 'quality_score': quality_score(metrics, issues, clones, tests)}

def metric_delta(before, after):
    """Execute metric_delta with validated inputs."""
    return {k: {'before': before.get(k), 'after': after.get(k), 'delta': after.get(k) - before.get(k) if isinstance(before.get(k), (int, float)) and isinstance(after.get(k), (int, float)) else None} for k in sorted(set(before) | set(after))}

def df_records(df):
    """Execute df_records with validated inputs."""
    if df is None:
        return []
    if isinstance(df, pd.DataFrame):
        return df.to_dict('records')
    return df

def comparative_model_table(report):
    """Execute comparative_model_table with validated inputs."""
    before = report.get('before_summary', {})
    after = report.get('after_summary', {})
    rows = [{'model': 'Rule-Based Agent', 'selection': report.get('rule_best_agent'), 'score': None, 'evidence': 'Static formula using issues, clones, and risk.'}, {'model': 'ML Agent Selector', 'selection': report.get('ml_selection', {}).get('selected_agent'), 'score': report.get('ml_selection', {}).get('best_predicted_reward'), 'evidence': 'RandomForest predicted reward from repository metrics.'}, {'model': 'RL Repair Policy', 'selection': report.get('rl_decision', {}).get('selected_action'), 'score': report.get('rl_decision', {}).get('estimated_q_value'), 'evidence': 'Q-learning action value using before/after reward history.'}, {'model': 'Hybrid Runtime Result', 'selection': report.get('best_agent'), 'score': after.get('quality_score'), 'evidence': 'Actual post-refactoring quality score after tests.'}]
    return rows

def performance_summary(report):
    """Execute performance_summary with validated inputs."""
    before = report.get('before_summary', {})
    after = report.get('after_summary', {})
    return [{'metric': 'Quality Score', 'before': before.get('quality_score'), 'after': after.get('quality_score'), 'delta': after.get('quality_score', 0) - before.get('quality_score', 0), 'better_when': 'higher'}, {'metric': 'Issues', 'before': before.get('issues'), 'after': after.get('issues'), 'delta': after.get('issues', 0) - before.get('issues', 0), 'better_when': 'lower'}, {'metric': 'Clones', 'before': before.get('clones'), 'after': after.get('clones'), 'delta': after.get('clones', 0) - before.get('clones', 0), 'better_when': 'lower'}, {'metric': 'Average Risk', 'before': before.get('avg_risk_factor'), 'after': after.get('avg_risk_factor'), 'delta': round(after.get('avg_risk_factor', 0) - before.get('avg_risk_factor', 0), 3), 'better_when': 'lower'}, {'metric': 'Average MI', 'before': before.get('average_mi'), 'after': after.get('average_mi'), 'delta': round(after.get('average_mi', 0) - before.get('average_mi', 0), 3), 'better_when': 'higher'}, {'metric': 'Tests Passed', 'before': before.get('tests_passed'), 'after': after.get('tests_passed'), 'delta': None, 'better_when': 'must be true'}]

def save_outputs(report, output_dir='outputs'):
    """Execute save_outputs with validated inputs."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / 'agentic_code_quality_report.json'
    md_path = out / 'agentic_code_quality_report.md'
    json_path.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    before = report.get('before_summary', {})
    after = report.get('after_summary', {})
    md = ['# Agentic AI Code Quality Report', '', '## Summary', f"- Best agent: **{report.get('best_agent', 'N/A')}**", f"- Rule-based best agent: **{report.get('rule_best_agent', 'N/A')}**", f"- ML selected agent: **{report.get('ml_selection', {}).get('selected_agent', 'N/A')}**", f"- RL selected action: **{report.get('rl_decision', {}).get('selected_action', 'N/A')}**", f"- Before quality: **{before.get('quality_score', 'N/A')}**", f"- After quality: **{after.get('quality_score', 'N/A')}**", f"- Tests passed after refactoring: **{report.get('after_tests', {}).get('passed', False)}**", '', '## Performance Summary', '```json', json.dumps(report.get('performance_summary', []), indent=2), '```', '', '## Model Evaluation', '```json', json.dumps(report.get('model_evaluation', []), indent=2, default=str), '```', '', '## GitHub Publish', '```json', json.dumps(report.get('github_publish', {}), indent=2, default=str), '```']
    md_path.write_text('\n'.join(md), encoding='utf-8')
    return {'json_report': str(json_path), 'markdown_report': str(md_path)}
