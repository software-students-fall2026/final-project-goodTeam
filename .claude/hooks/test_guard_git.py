"""Tests for guard-git.py. Run with: pytest .claude/hooks"""

import importlib.util
import json
import os
import subprocess
import sys

import pytest

HOOK = os.path.join(os.path.dirname(__file__), "guard-git.py")


def git(repo, *args):
    """Run a git command in the repo and return its output."""
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def write(repo, path, text="x\n"):
    """Create a file in the repo, making folders as needed."""
    full = repo / path
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(text)


def run_hook(repo, command, tool="Bash"):
    """Run the hook on a command; return (exit code, stdout, stderr)."""
    payload = {"tool_name": tool, "cwd": str(repo), "tool_input": {"command": command}}
    result = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


@pytest.fixture
def repo(tmp_path):
    """A git repo on a feature branch with one commit."""
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "README.md")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "init")
    git(tmp_path, "switch", "-q", "-c", "feat")
    return tmp_path


def assert_allowed(result):
    """Assert the hook neither blocked nor asked."""
    assert result == (0, "", "")


def assert_ask(result):
    """Assert the hook returned a PreToolUse ask decision."""
    code, out, _ = result
    assert code == 0
    output = json.loads(out)["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "ask"
    assert "ai/decisions.md is not staged" in output["permissionDecisionReason"]


def test_blocks_commit_push_merge_on_main(repo):
    """Commit, push and merge on main are blocked with exit 2."""
    git(repo, "switch", "-q", "main")
    for command in ("git commit -m x", "git push origin feat", "git merge feat"):
        code, out, err = run_hook(repo, command)
        assert code == 2 and out == ""
        assert "blocked on 'main'" in err


def test_blocks_push_to_main_from_feature_branch(repo):
    """Pushes that target main or master are blocked from any branch."""
    for command in (
        "git push origin main",
        "git push origin HEAD:main",
        "git push origin HEAD:refs/heads/master",
        "git push --force origin +main",
        "git push --all",
        "git status; git push origin main",
    ):
        assert run_hook(repo, command)[0] == 2


def test_blocks_inside_shell_wrapper_and_chain(repo):
    """A blocked command is still caught in bash -c or a chain."""
    git(repo, "switch", "-q", "main")
    assert run_hook(repo, "bash -c 'git commit -m x'")[0] == 2
    assert run_hook(repo, "ls && git commit -m x")[0] == 2


def test_allows_ordinary_commands(repo):
    """Non-guarded git commands and other tools are allowed."""
    for command in ("git status", "git log --oneline", "echo hello"):
        assert_allowed(run_hook(repo, command))
    assert_allowed(run_hook(repo, "git commit -m x", tool="Read"))


def test_allows_plain_commit_on_feature_branch(repo):
    """A commit of ordinary files on a feature branch is allowed."""
    write(repo, "notes.txt")
    git(repo, "add", ".")
    assert_allowed(run_hook(repo, "git commit -m x"))
    assert_allowed(run_hook(repo, "git push origin feat"))


def test_bad_input_is_allowed(repo):
    """Malformed hook input does not block."""
    result = subprocess.run(
        [sys.executable, HOOK],
        input="not json",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert run_hook(repo, "")[0] == 0


@pytest.mark.parametrize(
    "path",
    [
        "web-app/requirements.txt",
        "worker/requirements-dev.txt",
        "Pipfile",
        "worker/Dockerfile",
        "docker-compose.yml",
        "env.example",
        ".github/workflows/worker.yml",
    ],
)
def test_asks_for_dependency_config_and_ci_files(repo, path):
    """Staging these files without the decision log asks the human."""
    write(repo, path)
    git(repo, "add", ".")
    assert_ask(run_hook(repo, "git commit -m x"))


def test_asks_for_new_file_under_app(repo):
    """A newly added file under */app/ asks the human."""
    write(repo, "web-app/app/auth.py")
    git(repo, "add", ".")
    assert_ask(run_hook(repo, "git commit -m x"))


def test_modified_file_under_app_is_allowed(repo):
    """Editing an existing file under */app/ does not ask."""
    write(repo, "web-app/app/main.py")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "add main")
    write(repo, "web-app/app/main.py", "y\n")
    git(repo, "add", ".")
    assert_allowed(run_hook(repo, "git commit -m x"))


def test_decision_log_staged_with_changes_is_allowed(repo):
    """Staging ai/decisions.md alongside the change allows the commit."""
    write(repo, "worker/requirements.txt")
    write(repo, "ai/decisions.md")
    git(repo, "add", ".")
    assert_allowed(run_hook(repo, "git commit -m x"))


def test_commit_all_counts_unstaged_tracked_changes(repo):
    """git commit -a and -am see modified tracked files that are not staged."""
    write(repo, "env.example")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "add env")
    write(repo, "env.example", "changed\n")
    assert_allowed(run_hook(repo, "git commit -m x"))
    assert_ask(run_hook(repo, "git commit -am x"))
    assert_ask(run_hook(repo, "git commit --all -m x"))


def test_block_on_main_beats_ask(repo):
    """On main the commit is blocked, not merely asked about."""
    write(repo, "docker-compose.yml")
    git(repo, "add", ".")
    git(repo, "switch", "-q", "main")
    code, out, err = run_hook(repo, "git commit -m x")
    assert code == 2 and out == "" and "blocked on 'main'" in err


def test_git_dash_c_directory_is_used(repo, tmp_path_factory):
    """git -C <dir> inspects that repo, not the hook's working directory."""
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    write(repo, "docker-compose.yml")
    git(repo, "add", ".")
    assert_ask(run_hook(elsewhere, f"git -C {repo} commit -m x"))


def test_module_imports():
    """The hook module loads, so pylint and pytest see the same code."""
    spec = importlib.util.spec_from_file_location("guard_git", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.check_command("git status", ".") is None
