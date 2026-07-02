# Agentic AI Code Quality Report

## Summary
- Best agent: **Hybrid Best Agent**
- Rule-based best agent: **Hybrid Best Agent**
- ML selected agent: **Hybrid Best Agent**
- RL selected action: **standard_cleanup**
- Before quality: **49**
- After quality: **77**
- Tests passed after refactoring: **True**

## Performance Summary
```json
[
  {
    "metric": "Quality Score",
    "before": 49,
    "after": 77,
    "delta": 28,
    "better_when": "higher"
  },
  {
    "metric": "Issues",
    "before": 48,
    "after": 9,
    "delta": -39,
    "better_when": "lower"
  },
  {
    "metric": "Clones",
    "before": 0,
    "after": 0,
    "delta": 0,
    "better_when": "lower"
  },
  {
    "metric": "Average Risk",
    "before": 9.299,
    "after": 6.207,
    "delta": -3.092,
    "better_when": "lower"
  },
  {
    "metric": "Average MI",
    "before": 85.682,
    "after": 89.656,
    "delta": 3.974,
    "better_when": "higher"
  },
  {
    "metric": "Tests Passed",
    "before": true,
    "after": true,
    "delta": null,
    "better_when": "must be true"
  }
]
```

## Model Evaluation
```json
[
  {
    "model": "Rule-Based Agent",
    "selection": "Hybrid Best Agent",
    "score": null,
    "evidence": "Static formula using issues, clones, and risk."
  },
  {
    "model": "ML Agent Selector",
    "selection": "Hybrid Best Agent",
    "score": 57.6309,
    "evidence": "RandomForest predicted reward from repository metrics."
  },
  {
    "model": "RL Repair Policy",
    "selection": "standard_cleanup",
    "score": 0.0,
    "evidence": "Q-learning action value using before/after reward history."
  },
  {
    "model": "Hybrid Runtime Result",
    "selection": "Hybrid Best Agent",
    "score": 77,
    "evidence": "Actual post-refactoring quality score after tests."
  }
]
```

## GitHub Publish
```json
{
  "requested": true,
  "publish_mode": "pr_merge_gh_cli",
  "base_branch": "main",
  "feature_branch": "agentic-ai-refactor",
  "copied": {
    "copied_count": 6,
    "skipped_count": 1,
    "copied_files": [
      "agent_action_log.json",
      "agent_memory.json",
      "app.py",
      "README.md",
      "requirements.txt",
      "tests\\test_syntax_smoke.py"
    ],
    "skipped_files": [
      "tests\\__pycache__\\test_syntax_smoke.cpython-310-pytest-9.1.1.pyc"
    ]
  },
  "commit_info": {
    "ok": true,
    "committed": true,
    "steps": [
      {
        "cmd": "git add .",
        "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
        "returncode": 0,
        "stdout": "",
        "stderr": "",
        "ok": true
      },
      {
        "cmd": "git commit -m Agentic AI code quality refactoring",
        "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
        "returncode": 0,
        "stdout": "[agentic-ai-refactor 8c36415] Agentic AI code quality refactoring\n 2 files changed, 205 insertions(+), 727 deletions(-)\n create mode 100644 tests/test_syntax_smoke.py\n",
        "stderr": "",
        "ok": true
      }
    ]
  },
  "push_info": {
    "ok": true,
    "remote": "origin",
    "branch": "agentic-ai-refactor",
    "step": {
      "cmd": "git push -u origin agentic-ai-refactor",
      "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
      "returncode": 0,
      "stdout": "branch 'agentic-ai-refactor' set up to track 'origin/agentic-ai-refactor'.\n",
      "stderr": "remote: \nremote: Create a pull request for 'agentic-ai-refactor' on GitHub by visiting:        \nremote:      https://github.com/prithvi1029/autobid-arena-ai/pull/new/agentic-ai-refactor        \nremote: \nTo https://github.com/prithvi1029/autobid-arena-ai\n * [new branch]      agentic-ai-refactor -> agentic-ai-refactor\n",
      "ok": true
    },
    "note": "No token is collected. Push works only if local Git is already authenticated via Git Credential Manager or SSH."
  },
  "merge_info": {},
  "pr_info": {
    "ok": false,
    "reason": "GitHub CLI `gh` is not installed or not on PATH."
  },
  "pushed": true,
  "merged": false,
  "ok": false,
  "safe_note": "No GitHub token is requested or stored. This uses your machine's existing Git or GitHub CLI authentication.",
  "checkout_base_start": {
    "cmd": "git checkout main",
    "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
    "returncode": 0,
    "stdout": "Your branch is up to date with 'origin/main'.\n",
    "stderr": "Already on 'main'\n",
    "ok": true
  },
  "pull_base_start": {
    "cmd": "git pull --ff-only origin main",
    "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
    "returncode": 0,
    "stdout": "Already up to date.\n",
    "stderr": "From https://github.com/prithvi1029/autobid-arena-ai\n * branch            main       -> FETCH_HEAD\n",
    "ok": true
  },
  "checkout_feature": {
    "cmd": "git checkout -B agentic-ai-refactor",
    "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
    "returncode": 0,
    "stdout": "",
    "stderr": "Switched to a new branch 'agentic-ai-refactor'\n",
    "ok": true
  },
  "status_before_commit": {
    "cmd": "git status --short",
    "cwd": "D:\\final_auto_push_merge\\final_agentic_code_quality_repo\\outputs\\github_work\\autobid-arena-ai",
    "returncode": 0,
    "stdout": " M app.py\n?? tests/\n",
    "stderr": "",
    "ok": true
  },
  "reason": "GitHub CLI `gh` is not installed or not on PATH."
}
```