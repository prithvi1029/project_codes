import json, random
from pathlib import Path
from typing import Dict, Any
ACTIONS = ['standard_cleanup', 'formatting_only', 'imports_only', 'exception_safety', 'docstring_repair', 'full_safe_cleanup', 'aggressive_cleanup']

def state_key(summary):
    """Execute state_key with validated inputs."""
    issues = summary.get('issues', 0)
    risk = summary.get('avg_risk_factor', 0)
    clones = summary.get('clones', 0)
    ib = 'low' if issues < 5 else 'medium' if issues < 15 else 'high'
    rb = 'low' if risk < 6 else 'medium' if risk < 12 else 'high'
    cb = 'none' if clones == 0 else 'some' if clones < 4 else 'many'
    return f'issues={ib}|risk={rb}|clones={cb}'

def load_q(path):
    """Execute load_q with validated inputs."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return {}

def save_q(q, path):
    """Execute save_q with validated inputs."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(q, indent=2), encoding='utf-8')

def choose_action(summary, q_path='outputs/rl_q_table.json', epsilon=0.15):
    """Execute choose_action with validated inputs."""
    q = load_q(q_path)
    s = state_key(summary)
    q.setdefault(s, {a: 0.0 for a in ACTIONS})
    if random.random() < epsilon:
        action = random.choice(ACTIONS)
        reason = 'epsilon exploration'
    else:
        action = max(q[s], key=q[s].get)
        reason = 'max Q-value exploitation'
    return {'state': s, 'selected_action': action, 'estimated_q_value': round(q[s].get(action, 0.0), 4), 'reason': reason, 'q_values': q[s]}

def reward(before, after, tests, files_changed=0):
    """Execute reward with validated inputs."""
    quality_delta = after.get('quality_score', 0) - before.get('quality_score', 0)
    issue_reduction = before.get('issues', 0) - after.get('issues', 0)
    clone_reduction = before.get('clones', 0) - after.get('clones', 0)
    risk_reduction = before.get('avg_risk_factor', 0) - after.get('avg_risk_factor', 0)
    return round(2 * quality_delta + 1.5 * issue_reduction + 1.0 * clone_reduction + 2 * risk_reduction + (10 if tests.get('passed') else -25) - 0.2 * files_changed, 4)

def update_q(before_summary, action, reward_value, q_path='outputs/rl_q_table.json', alpha=0.3):
    """Execute update_q with validated inputs."""
    q = load_q(q_path)
    s = state_key(before_summary)
    q.setdefault(s, {a: 0.0 for a in ACTIONS})
    old = q[s].get(action, 0.0)
    q[s][action] = round(old + alpha * (reward_value - old), 4)
    save_q(q, q_path)
    return {'state': s, 'action': action, 'old_q': round(old, 4), 'new_q': q[s][action], 'reward': reward_value, 'q_path': q_path}
