# pylint: disable=invalid-name
"""PreToolUse hook: block git commit, push and merge on main or master.

Reads the tool call as JSON on standard input. Exits with code 2 and a
message on standard error to block the call, and with 0 to allow it.
"""

import json
import os
import shlex
import subprocess
import sys

PROTECTED = ("main", "master")
GUARDED_SUBCOMMANDS = ("commit", "push", "merge")
SHELLS = ("sh", "bash", "zsh", "dash")
OPTIONS_WITH_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")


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


def check_segment(words, base_directory):
    """Return a block message for one simple command, or None to allow it."""
    if os.path.basename(words[0]) in SHELLS and "-c" in words:
        inner = words[words.index("-c") + 1 :]
        return check_command(inner[0], base_directory) if inner else None
    git_words = find_git(words)
    if not git_words:
        return None
    directory, subcommand, arguments = parse_git(git_words)
    if subcommand not in GUARDED_SUBCOMMANDS:
        return None
    if subcommand == "push" and targets_protected_branch(arguments):
        return "git push to main or master is blocked. Push a feature branch."
    branch = current_branch(directory or base_directory)
    if branch in PROTECTED:
        return (
            f"git {subcommand} is blocked on '{branch}'. "
            "Create a feature branch first: git switch -c <branch>."
        )
    return None


def check_command(command, base_directory):
    """Return a block message if the command line must be blocked, else None."""
    try:
        segments = split_segments(command)
    except ValueError:
        return None
    for words in segments:
        message = check_segment(words, base_directory)
        if message:
            return message
    return None


def main():
    """Read the hook input, then exit 2 if the Bash command must be blocked."""
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    command = (data.get("tool_input") or {}).get("command")
    if data.get("tool_name") != "Bash" or not isinstance(command, str):
        return 0
    message = check_command(command, data.get("cwd") or os.getcwd())
    if message:
        print(f"guard-git: {message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
