import time, pandas as pd
from agent_core.scanner import scan_repository, detect_smells, detect_clones
from agent_core.refactor import apply_refactoring
from agent_core.test_runner import run_tests
from agent_core.reporter import summarize, metric_delta, save_outputs, df_records, comparative_model_table, performance_summary
from agent_core.github_ops import clone_or_update, publish_refactored_to_github
from agent_core.llm_tools import has_groq_key, has_tavily_key, groq_chat, tavily_search, build_llm_refactoring_prompt
from agent_core.ml_selector import select_agent, append_history
from agent_core.rl_policy import choose_action, reward as rl_reward, update_q
AGENT_PROFILES = [{'agent': 'Rule-Based Agent', 'description': 'Threshold-based smell repair.', 'repair_power': 0.55, 'explainability': 0.9, 'risk_control': 0.7, 'adaptivity': 0.3}, {'agent': 'RAG Repair Agent', 'description': 'Uses repair database and Tavily retrieval.', 'repair_power': 0.7, 'explainability': 0.8, 'risk_control': 0.75, 'adaptivity': 0.6}, {'agent': 'LLM Reasoning Agent', 'description': 'Uses Groq to reason about risks and repairs.', 'repair_power': 0.75, 'explainability': 0.75, 'risk_control': 0.7, 'adaptivity': 0.85}, {'agent': 'Hybrid Best Agent', 'description': 'Combines rules, RAG, LLM reasoning, scoring, ML, RL, and tests.', 'repair_power': 0.88, 'explainability': 0.85, 'risk_control': 0.92, 'adaptivity': 0.85}]

def load_repair_rules(path='repair_database/repair_rules.csv'):
    """Execute load_repair_rules with validated inputs."""
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame(columns=['issue_type', 'repair_strategy', 'explanation'])

def retrieve_repairs(issues, top_k=3):
    """Execute retrieve_repairs with validated inputs."""
    rules = load_repair_rules()
    results = []
    if issues is None or issues.empty:
        return results
    for (_, issue) in issues.iterrows():
        issue_type = str(issue.get('issue_type', 'unknown')).lower()
        if rules.empty:
            results.append({'issue_id': issue.get('issue_id'), 'issue_type': issue_type, 'retrieved_repairs': []})
            continue
        temp = rules.copy()
        temp['similarity'] = temp['issue_type'].astype(str).str.lower().apply(lambda x: 1.0 if x == issue_type else 0.7 if x in issue_type or issue_type in x else 0.15)
        temp = temp.sort_values('similarity', ascending=False).head(top_k)
        results.append({'issue_id': issue.get('issue_id'), 'issue_type': issue.get('issue_type'), 'retrieved_repairs': temp.to_dict('records')})
    return results

def score_agents(before_summary, use_llm=False, use_tavily=False, use_ml=False, use_rl=False):
    """Execute score_agents with validated inputs."""
    issue_count = before_summary.get('issues', 0)
    clone_count = before_summary.get('clones', 0)
    avg_risk = before_summary.get('avg_risk_factor', 0.0)
    rows = []
    for profile in AGENT_PROFILES:
        expected_gain = profile['repair_power'] * min(issue_count, 40) * 0.8 + profile['risk_control'] * min(avg_risk, 20) * 1.5 + profile['adaptivity'] * min(clone_count, 10) * 1.2
        safety = profile['risk_control'] * 25
        explanation = profile['explainability'] * 15
        bonus = 0
        if use_llm and 'LLM' in profile['agent']:
            bonus += 6
        if use_tavily and 'RAG' in profile['agent']:
            bonus += 5
        if use_llm and use_tavily and ('Hybrid' in profile['agent']):
            bonus += 10
        if use_ml and 'Hybrid' in profile['agent']:
            bonus += 4
        if use_rl and 'Hybrid' in profile['agent']:
            bonus += 4
        score = round(expected_gain + safety + explanation + bonus, 3)
        rows.append({**profile, 'expected_gain': round(expected_gain, 3), 'selection_score': score})
    return pd.DataFrame(rows).sort_values('selection_score', ascending=False)

def build_tavily_context(use_tavily):
    """Execute build_tavily_context with validated inputs."""
    if not use_tavily:
        return {'used': False, 'results': [], 'answer': ''}
    if not has_tavily_key():
        return {'used': False, 'error': 'TAVILY_API_KEY is not set.', 'results': [], 'answer': ''}
    return tavily_search('software refactoring code smells cyclomatic complexity maintainability index clone detection best practices', max_results=5)

class SupervisorAgent:
    """SupervisorAgent component."""

    def __init__(self, output_dir='outputs', safe_copy=True, aggressive=False, use_llm=False, use_tavily=False, use_ml=True, use_rl=True, groq_model='llama-3.1-8b-instant'):
        """Execute __init__ with validated inputs."""
        self.output_dir = output_dir
        self.safe_copy = safe_copy
        self.aggressive = aggressive
        self.use_llm = use_llm
        self.use_tavily = use_tavily
        self.use_ml = use_ml
        self.use_rl = use_rl
        self.groq_model = groq_model

    def analyze_local(self, repo_path):
        """Execute analyze_local with validated inputs."""
        before_tests = run_tests(repo_path, stage_name='before_tests', generate_if_missing=False)
        metrics = scan_repository(repo_path)
        issues = detect_smells(metrics)
        clones = detect_clones(repo_path)
        summary = summarize(metrics, issues, clones, before_tests)
        repairs = retrieve_repairs(issues)
        tavily_context = build_tavily_context(self.use_tavily)
        comparison = score_agents(summary, self.use_llm, self.use_tavily, self.use_ml, self.use_rl)
        rule_best = comparison.iloc[0]['agent'] if not comparison.empty else 'Rule-Based Agent'
        best_agent = rule_best
        ml_selection = {'used': False, 'selected_agent': rule_best, 'reason': 'ML disabled.', 'predictions': [], 'model_metrics': {}, 'best_predicted_reward': None}
        if self.use_ml:
            ml = select_agent(summary, rule_best=rule_best, history_path=f'{self.output_dir}/agent_history.jsonl')
            ml_selection = {'used': ml.used, 'selected_agent': ml.selected_agent, 'reason': ml.reason, 'predictions': ml.predictions, 'model_metrics': ml.model_metrics, 'best_predicted_reward': ml.model_metrics.get('best_predicted_reward')}
            best_agent = ml.selected_agent
        rl_decision = {'used': False, 'selected_action': 'standard_cleanup', 'reason': 'RL disabled.'}
        if self.use_rl:
            rl_decision = choose_action(summary, q_path=f'{self.output_dir}/rl_q_table.json')
            rl_decision['used'] = True
        llm_analysis = {'used': False, 'content': ''}
        if self.use_llm:
            if not has_groq_key():
                llm_analysis = {'used': False, 'error': 'GROQ_API_KEY is not set.', 'content': ''}
            else:
                issue_records = issues.to_dict('records') if issues is not None and (not issues.empty) else []
                tavily_text = ''
                if tavily_context.get('ok'):
                    tavily_text = tavily_context.get('answer', '')
                    for result in tavily_context.get('results', [])[:5]:
                        tavily_text += f"\n- {result.get('title')}: {result.get('content')}"
                prompt = build_llm_refactoring_prompt(summary, issue_records, 0 if clones is None else len(clones), tavily_text)
                llm_analysis = groq_chat(prompt, model=self.groq_model)
                llm_analysis['used'] = True
        return {'repo_path': str(repo_path), 'best_agent': best_agent, 'rule_best_agent': rule_best, 'before_tests': before_tests, 'before_metrics': df_records(metrics), 'before_issues': df_records(issues), 'before_clones': df_records(clones), 'before_summary': summary, 'repair_retrieval': repairs, 'agent_comparison': df_records(comparison), 'ml_selection': ml_selection, 'rl_decision': rl_decision, 'tavily_retrieval': tavily_context, 'llm_analysis': llm_analysis, 'configuration': {'use_llm': self.use_llm, 'use_tavily': self.use_tavily, 'use_ml': self.use_ml, 'use_rl': self.use_rl, 'groq_model': self.groq_model, 'aggressive': self.aggressive}}

    def repair_local(self, repo_path, publish_to_github=False, git_worktree=None, commit_message='Agentic AI code quality refactoring', publish_mode='pr_merge_gh_cli', base_branch='main', feature_branch='agentic-ai-refactor', pr_title='Agentic AI automatic refactoring', pr_body='Automated refactoring generated by the Agentic AI Code Quality app.', merge_method='merge'):
        """Execute repair_local with validated inputs."""
        started = time.time()
        before = self.analyze_local(repo_path)
        action = before.get('rl_decision', {}).get('selected_action', 'standard_cleanup')
        refactor_result = apply_refactoring(repo_path, self.output_dir, safe_copy=self.safe_copy, aggressive=self.aggressive, action=action)
        refactored_repo = refactor_result['refactored_repo']
        after_tests = run_tests(refactored_repo, stage_name='after_tests', generate_if_missing=True)
        after_metrics = scan_repository(refactored_repo)
        after_issues = detect_smells(after_metrics)
        after_clones = detect_clones(refactored_repo)
        after_summary = summarize(after_metrics, after_issues, after_clones, after_tests)
        report = {**before, 'refactored_repo': refactored_repo, 'refactor_result': refactor_result, 'after_tests': after_tests, 'after_metrics': df_records(after_metrics), 'after_issues': df_records(after_issues), 'after_clones': df_records(after_clones), 'after_summary': after_summary, 'metric_delta': metric_delta(before['before_summary'], after_summary), 'runtime_seconds': round(time.time() - started, 3)}
        reward_value = rl_reward(before['before_summary'], after_summary, after_tests, refactor_result.get('stats', {}).get('files_changed', 0))
        report['rl_reward'] = reward_value
        if self.use_rl:
            report['rl_update'] = update_q(before['before_summary'], action, reward_value, q_path=f'{self.output_dir}/rl_q_table.json')
        report['performance_summary'] = performance_summary(report)
        report['model_evaluation'] = comparative_model_table(report)
        append_history(report, f'{self.output_dir}/agent_history.jsonl')
        report['github_publish'] = {'requested': False, 'note': 'Not requested. No GitHub token is required or collected.'}
        if publish_to_github and git_worktree:
            report['github_publish'] = publish_refactored_to_github(refactored_repo, git_worktree, commit_message, do_push=True, publish_mode=publish_mode, base_branch=base_branch, feature_branch=feature_branch, pr_title=pr_title, pr_body=pr_body, merge_method=merge_method)
        report['outputs'] = save_outputs(report, self.output_dir)
        return report

    def repair_github_public(self, repo_url, base_branch='main', publish_to_github=False, commit_message='Agentic AI code quality refactoring', publish_mode='pr_merge_gh_cli', feature_branch='agentic-ai-refactor', pr_title='Agentic AI automatic refactoring', pr_body='Automated refactoring generated by the Agentic AI Code Quality app.', merge_method='merge'):
        """Execute repair_github_public with validated inputs."""
        (local_repo, clone_info) = clone_or_update(repo_url, self.output_dir, base_branch=base_branch)
        report = self.repair_local(local_repo, publish_to_github=publish_to_github, git_worktree=local_repo, commit_message=commit_message, publish_mode=publish_mode, base_branch=base_branch, feature_branch=feature_branch, pr_title=pr_title, pr_body=pr_body, merge_method=merge_method)
        report['github_public'] = {'clone_info': clone_info, 'note': 'No GitHub token is used. Push only works if your local Git credential manager or SSH is already authenticated.'}
        report['outputs'] = save_outputs(report, self.output_dir)
        return report
