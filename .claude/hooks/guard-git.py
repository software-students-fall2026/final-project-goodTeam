# pylint: disable=invalid-name
"""PreToolUse hook: guard git commands run by Claude Code.

Reads the tool call as JSON on standard input. It blocks git commit, push
and merge on main or master (exit code 2, message on standard error). It asks
the human before a commit that stages dependency, config, CI or structure
changes without ai/decisions.md (JSON "ask" decision on standard output).
Otherwise it exits 0 to allow the call.
"""

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys

PROTECTED = ("main", "master")
GUARDED_SUBCOMMANDS = ("commit", "push", "merge")
SHELLS = ("sh", "bash", "zsh", "dash")
OPTIONS_WITH_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
DECISION_LOG = "ai/decisions.md"
DECISION_NAME_PATTERNS = (
    "requirements*.txt",
    "Pipfile",
    "Dockerfile*",
    "docker-compose.yml",
    "env.example",
)
WORKFLOWS_PREFIX = ".github/workflows/"
NEW_FILE_PATTERN = "*/app/*"
ASK_REASON = (
    "Staged changes touch dependencies, config, CI or structure, and "
    "ai/decisions.md is not staged. Add a decision-log entry, or approve if "
    "no decision was made."
)


def split_segments(command):
    """Split a shell command line into lists of words, one per simple command."""
    lexer = shlex.shlex(
        command.replace("\n", " ; "), posix=True, punctuation_chars=True
    )
    lexer.whitespace_split = True
    segments = [[]]
    for token in lexer:
        if token and set(token) <= set(";&|()"):
            segments.append([])
        else:
            segments[-1].append(token)
    return [segment for segment in segments if segment]


def current_branch(directory):
    """Return the checked-out branch in the directory, or None if unknown."""
    try:
        result = subprocess.run(
            ["git", "-C", directory, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def parse_git(words):
    """Return (directory override, subcommand, arguments) for a git command."""
    directory = None
    index = 1
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        if option == "-C" and index + 1 < len(words):
            directory = words[index + 1]
        index += 2 if option in OPTIONS_WITH_VALUE else 1
    if index >= len(words):
        return directory, None, []
    return directory, words[index], words[index + 1 :]


def targets_protected_branch(arguments):
    """Return True if any push argument names main or master."""
    for argument in arguments:
        if argument in ("--all", "--mirror"):
            return True
        if argument.startswith("-"):
            continue
        name = argument.split(":")[-1].lstrip("+")
        if name.removeprefix("refs/heads/") in PROTECTED:
            return True
    return False


def find_git(words):
    """Return the words starting at the git executable, or None."""
    for index, word in enumerate(words):
        if os.path.basename(word) == "git":
            return words[index:]
        if "=" not in word and word not in ("sudo", "env", "command", "exec"):
            return None
    return None


def changed_files(directory, include_unstaged):
    """Return (status letter, path) pairs for files the commit will include."""
    command = ["git", "-C", directory, "diff", "--name-status"]
    if include_unstaged:
        command.append("HEAD")
    else:
        command.append("--cached")
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0 and include_unstaged:
        return changed_files(directory, False)
    pairs = []
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) >= 2:
            pairs.append((fields[0][:1], fields[-1]))
    return pairs


def commits_everything(arguments):
    """Return True if the commit arguments include the -a or --all flag."""
    for argument in arguments:
        if argument == "--all":
            return True
        if re.fullmatch(r"-[A-Za-z]+", argument) and "a" in argument:
            return True
    return False


def touches_decision_areas(files):
    """Return True if the changed files need a decision-log entry."""
    for status, path in files:
        name = os.path.basename(path)
        if any(fnmatch.fnmatch(name, p) for p in DECISION_NAME_PATTERNS):
            return True
        if path.startswith(WORKFLOWS_PREFIX):
            return True
        if status == "A" and fnmatch.fnmatch(path, NEW_FILE_PATTERN):
            return True
    return False


def needs_decision_entry(directory, arguments):
    """Return True if a commit changes decision areas without the log."""
    files = changed_files(directory, commits_everything(arguments))
    if any(path == DECISION_LOG for _, path in files):
        return False
    return touches_decision_areas(files)


def check_git(git_words, base_directory):
    """Return ("block" or "ask", message) for one git command, or None."""
    directory, subcommand, arguments = parse_git(git_words)
    if subcommand not in GUARDED_SUBCOMMANDS:
        return None
    if subcommand == "push" and targets_protected_branch(arguments):
        message = "git push to main or master is blocked. Push a feature branch."
        return "block", message
    directory = directory or base_directory
    branch = current_branch(directory)
    if branch in PROTECTED:
        return "block", (
            f"git {subcommand} is blocked on '{branch}'. "
            "Create a feature branch first: git switch -c <branch>."
        )
    if subcommand == "commit" and needs_decision_entry(directory, arguments):
        return "ask", ASK_REASON
    return None


def check_segment(words, base_directory):
    """Return ("block" or "ask", message) for one simple command, or None."""
    if os.path.basename(words[0]) in SHELLS and "-c" in words:
        inner = words[words.index("-c") + 1 :]
        return check_command(inner[0], base_directory) if inner else None
    git_words = find_git(words)
    if not git_words:
        return None
    return check_git(git_words, base_directory)


def check_command(command, base_directory):
    """Return the strongest ("block" or "ask", message) for a command line."""
    try:
        segments = split_segments(command)
    except ValueError:
        return None
    ask = None
    for words in segments:
        result = check_segment(words, base_directory)
        if result and result[0] == "block":
            return result
        ask = ask or result
    return ask


def main():
    """Read the hook input; block with exit 2, ask with JSON, or allow."""
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    command = (data.get("tool_input") or {}).get("command")
    if data.get("tool_name") != "Bash" or not isinstance(command, str):
        return 0
    result = check_command(command, data.get("cwd") or os.getcwd())
    if not result:
        return 0
    decision, message = result
    if decision == "block":
        print(f"guard-git: {message}", file=sys.stderr)
        return 2
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": message,
        }
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
