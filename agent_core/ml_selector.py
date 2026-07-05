from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any, List
import json, pandas as pd
try:
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import mean_absolute_error, r2_score
except Exception:
    RandomForestRegressor = None
AGENTS = ['Rule-Based Agent', 'RAG Repair Agent', 'LLM Reasoning Agent', 'Hybrid Best Agent']

@dataclass
class MLResult:
    """MLResult component."""
    used: bool
    selected_agent: str
    reason: str
    predictions: List[Dict[str, Any]]
    model_metrics: Dict[str, Any]

def features(summary):
    """Execute features with validated inputs."""
    return {'functions': float(summary.get('functions', 0)), 'issues': float(summary.get('issues', 0)), 'clones': float(summary.get('clones', 0)), 'avg_risk_factor': float(summary.get('avg_risk_factor', 0)), 'average_mi': float(summary.get('average_mi', 100)), 'tests_passed_num': 1.0 if summary.get('tests_passed', False) else 0.0}

def synthetic_data():
    """Execute synthetic_data with validated inputs."""
    rows = []
    for issues in [0, 2, 5, 10, 20, 35]:
        for clones in [0, 1, 3, 6]:
            for risk in [2, 6, 10, 15, 20]:
                for mi in [35, 55, 70, 85]:
                    for agent in AGENTS:
                        reward = {'Rule-Based Agent': 0.9 * issues + 0.4 * risk + 0.2 * clones, 'RAG Repair Agent': 1.1 * issues + 0.5 * risk + 0.6 * clones, 'LLM Reasoning Agent': 1.0 * issues + 0.8 * risk + 0.7 * clones, 'Hybrid Best Agent': 1.3 * issues + 0.9 * risk + 0.9 * clones + 3}[agent]
                        if mi < 55:
                            reward += 2
                        if risk > 12 and agent == 'Hybrid Best Agent':
                            reward += 3
                        rows.append({'functions': 30, 'issues': issues, 'clones': clones, 'avg_risk_factor': risk, 'average_mi': mi, 'tests_passed_num': 1.0, 'agent': agent, 'reward': reward})
    return pd.DataFrame(rows)

def load_history(path):
    """Execute load_history with validated inputs."""
    p = Path(path)
    rows = []
    if not p.exists():
        return pd.DataFrame()
    for line in p.read_text(encoding='utf-8').splitlines():
        try:
            item = json.loads(line)
            before = item.get('before_summary', {})
            after = item.get('after_summary', {})
            row = features(before)
            row['agent'] = item.get('best_agent', 'Rule-Based Agent')
            row['reward'] = 2 * (after.get('quality_score', 0) - before.get('quality_score', 0)) + 1.5 * (before.get('issues', 0) - after.get('issues', 0)) + 10 * (1 if item.get('after_tests', {}).get('passed') else 0)
            rows.append(row)
        except Exception:
            pass
    return pd.DataFrame(rows)

def train(path):
    """Execute train with validated inputs."""
    if RandomForestRegressor is None:
        return {'ok': False, 'error': 'scikit-learn is not installed.', 'model': None}
    df = load_history(path)
    source = 'history'
    if len(df) < 20:
        df = synthetic_data()
        source = 'synthetic_bootstrap'
    enc = pd.get_dummies(df, columns=['agent'])
    X = enc.drop(columns=['reward'])
    y = enc['reward']
    (Xtr, Xte, ytr, yte) = train_test_split(X, y, test_size=0.25, random_state=42)
    model = RandomForestRegressor(n_estimators=160, max_depth=8, random_state=42).fit(Xtr, ytr)
    pred = model.predict(Xte)
    return {'ok': True, 'model': model, 'columns': list(X.columns), 'metrics': {'training_source': source, 'rows': int(len(df)), 'mae': round(float(mean_absolute_error(yte, pred)), 4), 'r2': round(float(r2_score(yte, pred)), 4)}}

def select_agent(summary, rule_best='Rule-Based Agent', history_path='outputs/agent_history.jsonl'):
    """Execute select_agent with validated inputs."""
    t = train(history_path)
    if not t.get('ok'):
        return MLResult(False, rule_best, t.get('error', 'ML unavailable'), [], {})
    base = features(summary)
    preds = []
    for agent in AGENTS:
        row = dict(base)
        for a in AGENTS:
            row[f'agent_{a}'] = 1.0 if a == agent else 0.0
        X = pd.DataFrame([row])
        for c in t['columns']:
            if c not in X:
                X[c] = 0.0
        val = float(t['model'].predict(X[t['columns']])[0])
        preds.append({'agent': agent, 'predicted_reward': round(val, 4)})
    preds = sorted(preds, key=lambda r: r['predicted_reward'], reverse=True)
    return MLResult(True, preds[0]['agent'], 'Selected by RandomForestRegressor predicted reward.', preds, {**t['metrics'], 'best_predicted_reward': preds[0]['predicted_reward']})

def append_history(report, path):
    """Execute append_history with validated inputs."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    record = {'best_agent': report.get('best_agent'), 'before_summary': report.get('before_summary', {}), 'after_summary': report.get('after_summary', {}), 'after_tests': report.get('after_tests', {})}
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps(record, default=str) + '\n')
