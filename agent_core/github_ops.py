import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

EXCLUDED_DIRS = {
    ".git",
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "dist",
    "build",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp"}


def run(cmd: List[str], cwd: Optional[str] = None, timeout: int = 120) -> Dict:
    """Run a command safely and return structured diagnostics."""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "cmd": " ".join(cmd),
            "cwd": cwd,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "ok": result.returncode == 0,
        }
    except Exception as exc:
        return {
            "cmd": " ".join(cmd),
            "cwd": cwd,
            "returncode": 1,
            "stdout": "",
            "stderr": str(exc),
            "ok": False,
        }


def owner_repo(repo_url: str) -> Tuple[str, str]:
    repo_url = repo_url.strip()
    patterns = [
        r"^https://github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?/?$",
        r"^git@github\.com:([^/\s]+)/([^/\s]+?)(?:\.git)?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, repo_url)
        if match:
            return match.group(1), match.group(2)
    raise ValueError("Invalid GitHub repository URL.")


def repo_name(repo_url: str) -> str:
    return owner_repo(repo_url)[1]


def clone_or_update(repo_url: str, output_dir: str, base_branch: str = "main") -> Tuple[str, Dict]:
    """Clone a public GitHub repository or update an existing local copy."""
    work = Path(output_dir).resolve() / "github_work"
    work.mkdir(parents=True, exist_ok=True)
    local = work / repo_name(repo_url)

    info = {
        "repo_url": repo_url,
        "local_path": str(local),
        "base_branch": base_branch,
        "steps": [],
    }

    if local.exists():
        info["action"] = "updated"
        commands = [
            ["git", "fetch", "origin"],
            ["git", "checkout", base_branch],
            ["git", "pull", "--ff-only", "origin", base_branch],
        ]
        for cmd in commands:
            step = run(cmd, cwd=str(local), timeout=180)
            info["steps"].append(step)
            if not step["ok"]:
                info["success"] = False
                info["reason"] = step["stderr"] or step["stdout"]
                return str(local), info
    else:
        info["action"] = "cloned"
        step = run(["git", "clone", "--branch", base_branch, repo_url, str(local)], timeout=300)
        info["steps"].append(step)
        if not step["ok"]:
            info["success"] = False
            info["reason"] = step["stderr"] or step["stdout"]
            return str(local), info

    info["success"] = True
    return str(local), info


def should_copy_file(relative_path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in relative_path.parts):
        return False
    if relative_path.suffix in EXCLUDED_SUFFIXES:
        return False
    return True


def copy_refactored_to_worktree(refactored_repo: str, git_repo: str) -> Dict:
    """Copy finalized refactored files into the Git worktree, excluding build/cache folders."""
    src_root = Path(refactored_repo).resolve()
    dst_root = Path(git_repo).resolve()
    copied, skipped = [], []

    for src in src_root.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(src_root)
        if not should_copy_file(rel):
            skipped.append(str(rel))
            continue
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied.append(str(rel))

    return {
        "copied_count": len(copied),
        "skipped_count": len(skipped),
        "copied_files": copied,
        "skipped_files": skipped,
    }


def git_status(repo_path: str) -> Dict:
    return run(["git", "status", "--short"], cwd=repo_path)


def current_branch(repo_path: str) -> str:
    step = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_path)
    return (step.get("stdout") or "main").strip() if step.get("ok") else "main"


def checkout_branch(repo_path: str, branch: str, create: bool = False) -> Dict:
    cmd = ["git", "checkout", "-B", branch] if create else ["git", "checkout", branch]
    return run(cmd, cwd=repo_path)


def commit_refactored_changes(git_repo: str, message: str = "Agentic AI code quality refactoring") -> Dict:
    """Stage and commit finalized refactored code."""
    steps = []
    add_step = run(["git", "add", "."], cwd=git_repo)
    steps.append(add_step)
    if not add_step["ok"]:
        return {"ok": False, "committed": False, "steps": steps, "reason": add_step["stderr"] or add_step["stdout"]}

    commit_step = run(["git", "commit", "-m", message], cwd=git_repo)
    steps.append(commit_step)
    text = (commit_step.get("stdout", "") + commit_step.get("stderr", "")).lower()
    if commit_step["ok"]:
        return {"ok": True, "committed": True, "steps": steps}
    if "nothing to commit" in text or "no changes added" in text:
        return {"ok": True, "committed": False, "steps": steps, "note": "No file changes were detected."}
    return {"ok": False, "committed": False, "steps": steps, "reason": commit_step["stderr"] or commit_step["stdout"]}


def push_branch(git_repo: str, branch: Optional[str] = None, remote: str = "origin") -> Dict:
    if not branch:
        branch = current_branch(git_repo)
    step = run(["git", "push", "-u", remote, branch], cwd=git_repo, timeout=300)
    return {
        "ok": step["ok"],
        "remote": remote,
        "branch": branch,
        "step": step,
        "note": "No token is collected. Push works only if local Git is already authenticated via Git Credential Manager or SSH.",
    }


def merge_branch_to_base(git_repo: str, source_branch: str, base_branch: str = "main", remote: str = "origin") -> Dict:
    """Merge a local feature branch into the base branch and push the base branch."""
    steps = []
    for cmd in [
        ["git", "checkout", base_branch],
        ["git", "pull", "--ff-only", remote, base_branch],
        ["git", "merge", "--no-ff", source_branch, "-m", f"Merge {source_branch} into {base_branch}"],
        ["git", "push", remote, base_branch],
    ]:
        step = run(cmd, cwd=git_repo, timeout=300)
        steps.append(step)
        if not step["ok"]:
            return {"ok": False, "source_branch": source_branch, "base_branch": base_branch, "steps": steps, "reason": step["stderr"] or step["stdout"]}
    return {"ok": True, "source_branch": source_branch, "base_branch": base_branch, "steps": steps}



def command_exists(cmd_name: str) -> bool:
    step = run(["where" if __import__('os').name == "nt" else "which", cmd_name], timeout=30)
    return step.get("ok", False)


def gh_pr_create(git_repo: str, base_branch: str, feature_branch: str, title: str, body: str = "") -> Dict:
    """Create a GitHub PR with GitHub CLI. Requires `gh auth login` already completed."""
    if not command_exists("gh"):
        return {"ok": False, "reason": "GitHub CLI `gh` is not installed or not on PATH."}
    cmd = [
        "gh", "pr", "create",
        "--base", base_branch,
        "--head", feature_branch,
        "--title", title,
        "--body", body or title,
    ]
    step = run(cmd, cwd=git_repo, timeout=300)
    out = (step.get("stdout") or "") + (step.get("stderr") or "")
    # If a PR already exists, gh returns non-zero. Try to view the existing PR.
    if not step["ok"] and "already exists" in out.lower():
        view = run(["gh", "pr", "view", feature_branch, "--json", "url,number,state"], cwd=git_repo, timeout=120)
        return {"ok": view.get("ok", False), "step": step, "existing_pr": view, "note": "PR already existed."}
    return {"ok": step["ok"], "step": step}


def gh_pr_merge(git_repo: str, feature_branch: str, merge_method: str = "merge", delete_branch: bool = False) -> Dict:
    """Merge a GitHub PR with GitHub CLI. Requires permissions and passing branch protection checks."""
    if not command_exists("gh"):
        return {"ok": False, "reason": "GitHub CLI `gh` is not installed or not on PATH."}
    method_flag = {"merge": "--merge", "squash": "--squash", "rebase": "--rebase"}.get(merge_method, "--merge")
    cmd = ["gh", "pr", "merge", feature_branch, method_flag]
    if delete_branch:
        cmd.append("--delete-branch")
    step = run(cmd, cwd=git_repo, timeout=300)
    return {"ok": step["ok"], "step": step}


def publish_refactored_to_github(
    refactored_repo: str,
    git_repo: str,
    commit_message: str,
    do_push: bool = False,
    publish_mode: str = "direct_push",
    base_branch: str = "main",
    feature_branch: str = "agentic-ai-refactor",
    pr_title: str = "Agentic AI automatic refactoring",
    pr_body: str = "Automated refactoring generated by the Agentic AI Code Quality app.",
    merge_method: str = "merge",
) -> Dict:
    """
    Publish finalized refactored code without collecting a GitHub token.

    Supported modes:
    - direct_push:
        Commit on the base branch and push base to origin.
    - branch_merge_push:
        Commit on a feature branch, push it, merge locally into base, then push base.
    - pr_merge_gh_cli:
        Commit on a feature branch, push it, create a PR with GitHub CLI, then merge the PR.
        This is the most GitHub-native automatic push+merge workflow, but it requires `gh auth login`.

    This function never accepts, stores, or prints a GitHub token. It uses existing local Git/GitHub CLI auth only.
    """
    result = {
        "requested": True,
        "publish_mode": publish_mode,
        "base_branch": base_branch,
        "feature_branch": feature_branch,
        "copied": {},
        "commit_info": {},
        "push_info": {},
        "merge_info": {},
        "pr_info": {},
        "pushed": False,
        "merged": False,
        "ok": False,
        "safe_note": "No GitHub token is requested or stored. This uses your machine's existing Git or GitHub CLI authentication.",
    }

    valid_modes = {"direct_push", "branch_merge_push", "pr_merge_gh_cli"}
    if publish_mode not in valid_modes:
        result["reason"] = f"Invalid publish_mode={publish_mode}. Use one of {sorted(valid_modes)}."
        return result

    # Start from an updated base branch so the generated branch is current.
    base_checkout = checkout_branch(git_repo, base_branch, create=False)
    result["checkout_base_start"] = base_checkout
    if not base_checkout.get("ok"):
        result["reason"] = base_checkout.get("stderr") or base_checkout.get("stdout")
        return result

    pull_base = run(["git", "pull", "--ff-only", "origin", base_branch], cwd=git_repo, timeout=300)
    result["pull_base_start"] = pull_base

    if publish_mode in {"branch_merge_push", "pr_merge_gh_cli"}:
        checkout = checkout_branch(git_repo, feature_branch, create=True)
        result["checkout_feature"] = checkout
        if not checkout.get("ok"):
            result["reason"] = checkout.get("stderr") or checkout.get("stdout")
            return result
    else:
        result["checkout_base"] = base_checkout

    # Copy final refactored files into the real Git worktree.
    result["copied"] = copy_refactored_to_worktree(refactored_repo, git_repo)
    result["status_before_commit"] = git_status(git_repo)
    result["commit_info"] = commit_refactored_changes(git_repo, commit_message)

    if not result["commit_info"].get("ok"):
        result["reason"] = result["commit_info"].get("reason")
        return result

    if not do_push:
        result["ok"] = True
        result["reason"] = "Committed locally only. Push was disabled."
        return result

    if publish_mode == "direct_push":
        result["push_info"] = push_branch(git_repo, branch=base_branch)
        result["pushed"] = result["push_info"].get("ok", False)
        result["merged"] = result["pushed"]
        result["ok"] = result["pushed"]
        if not result["ok"]:
            result["reason"] = result["push_info"].get("step", {}).get("stderr") or result["push_info"].get("step", {}).get("stdout")
        return result

    # Feature branch is always pushed for merge modes.
    result["push_info"] = push_branch(git_repo, branch=feature_branch)
    result["pushed"] = result["push_info"].get("ok", False)
    if not result["pushed"]:
        result["reason"] = result["push_info"].get("step", {}).get("stderr") or result["push_info"].get("step", {}).get("stdout")
        return result

    if publish_mode == "branch_merge_push":
        result["merge_info"] = merge_branch_to_base(git_repo, feature_branch, base_branch=base_branch)
        result["merged"] = result["merge_info"].get("ok", False)
        result["ok"] = result["merged"]
        if not result["ok"]:
            result["reason"] = result["merge_info"].get("reason")
        return result

    # GitHub-native PR merge mode using gh CLI.
    result["pr_info"] = gh_pr_create(
        git_repo=git_repo,
        base_branch=base_branch,
        feature_branch=feature_branch,
        title=pr_title,
        body=pr_body,
    )
    if not result["pr_info"].get("ok"):
        result["reason"] = result["pr_info"].get("reason") or result["pr_info"].get("step", {}).get("stderr") or result["pr_info"].get("step", {}).get("stdout")
        return result

    result["merge_info"] = gh_pr_merge(git_repo, feature_branch=feature_branch, merge_method=merge_method)
    result["merged"] = result["merge_info"].get("ok", False)
    result["ok"] = result["merged"]
    if not result["ok"]:
        result["reason"] = result["merge_info"].get("reason") or result["merge_info"].get("step", {}).get("stderr") or result["merge_info"].get("step", {}).get("stdout")
    return result

