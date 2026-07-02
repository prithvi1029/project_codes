# Final Agentic AI Code Quality Repository

This final version supports:

- Static code-quality scanning
- Code smell detection
- Clone detection
- Safe refactoring
- ML-based agent selection
- RL-based repair action selection
- Groq LLM reasoning
- Tavily retrieval
- Before/after performance evaluation in Streamlit
- Automatic GitHub push + PR creation + merge workflow without collecting a GitHub token

## Important GitHub publishing note

The app does **not** ask for a GitHub token. It uses your local Git authentication only.

Automatic push/merge works when your machine is already authenticated through one of these:

- Git Credential Manager
- GitHub CLI login
- SSH key authentication
- Existing cached GitHub credentials

For the most GitHub-native automatic merge mode, install GitHub CLI and run `gh auth login` once. The app then uses `gh pr create` and `gh pr merge`; it still never collects or stores a token.

If the branch is protected, GitHub may reject direct pushes or local merge pushes. In that case, use the generated feature branch and merge manually on GitHub.

## Setup

```powershell
cd D:\agentic_ai_code_quality_ml_rl\agentic_ai_code_quality_ml_rl
python -m venv venv
Set-ExecutionPolicy -Scope Process Bypass
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Optional API keys:

```powershell
$env:GROQ_API_KEY="your_groq_key"
$env:TAVILY_API_KEY="your_tavily_key"
```

## Streamlit

```powershell
streamlit run streamlit_app.py --server.port 8502
```

## CLI examples

Analyze only:

```powershell
python run_agent.py --github https://github.com/prithvi1029/autobid-arena-ai --use-ml --use-rl
```

Refactor + direct push to base branch:

```powershell
python run_agent.py --github https://github.com/prithvi1029/autobid-arena-ai --use-ml --use-rl --publish --publish-mode direct_push --base-branch main
```

Refactor + push feature branch + create PR + merge PR automatically using GitHub CLI:

```powershell
python run_agent.py --github https://github.com/prithvi1029/autobid-arena-ai --use-ml --use-rl --publish --publish-mode pr_merge_gh_cli --base-branch main --feature-branch agentic-ai-refactor
```

## What Streamlit prints

- Before quality
- After quality
- Issues before/after
- Clones before/after
- Average risk before/after
- Average maintainability before/after
- ML model predictions
- RL selected action and reward
- Agent comparison
- Groq analysis
- Tavily retrieved evidence
- Refactoring diffs
- Test diagnostics
- GitHub commit/push/merge results


## GitHub automatic push and merge from Streamlit

1. Authenticate once outside the app:

```powershell
gh auth login
git config --global user.name "Your Name"
git config --global user.email "your_email@example.com"
```

2. Run the app:

```powershell
streamlit run streamlit_app.py --server.port 8502
```

3. In the sidebar keep this enabled:

```text
Automatically commit, push, create PR, and merge finalized refactored code
```

4. Use publish mode:

```text
pr_merge_gh_cli
```

The app will execute: clone/update -> refactor -> test -> copy refactored files -> git add -> git commit -> git push feature branch -> gh pr create -> gh pr merge.

If branch protection requires reviews/checks, GitHub may block auto-merge; the app prints the exact error in the GitHub Publish tab.
