# Developer instructions: the agentic workflow

For teammates who have read `instructions-agentic.md` but have not seen this setup. The rules agents follow are in `AGENTS.md`; Claude Code also reads `CLAUDE.md`. Using Copilot, Codex or another tool instead? See [`non-claude-setup.md`](./non-claude-setup.md).

## One-time setup per computer

1. In the repo folder, set your identity (use your GitHub username):

   ```bash
   git config user.name "your-github-username"
   git config user.email "your-email@example.com"
   git config user.name
   ```

2. Turn on the commit-message hook:

   ```bash
   chmod a+x .githooks/commit-msg
   git config core.hooksPath .githooks
   ```

3. Check Python 3: `python3 --version` must print 3.x. The Claude guard hook needs `python3`.
4. Log in to GitHub with your own account and set the default repo:

   ```bash
   gh auth login
   gh auth refresh -h github.com -s project
   gh repo set-default software-students-fall2026/final-project-goodTeam
   gh auth status
   ```

5. Start Claude Code in the repo folder (`claude`) and trust the folder. Type `/hooks` and check that the `Stop` and `SessionEnd` hooks running `save-transcript.py` are listed (the `PreToolUse` guard and `PostToolUse` entries should be there too).
6. Ask a test question. Check that `ai/transcripts/<username>/claude/` now has a `.jsonl` and a `.meta.json`, and that the `.meta.json` shows your name and email. If not, fix it before any project work.

## The loop for each task

1. Pick an issue from the PulseCheck project board and assign yourself.
2. Make a branch from an up-to-date `main`:

   ```bash
   git switch main && git pull
   git switch -c <short-branch-name>
   ```

3. Start Claude Code (`claude`) in plan mode (Shift+Tab until plan mode shows). Give it the issue.
4. Read the plan. Reject or change it when it is wrong, and say why.
5. Implement in small steps. Read every diff yourself.
6. Run the tests, `pylint` and `black` yourself, and run the app (`docker compose up --build`, with a `.env` copied from `env.example`).
7. Check the decision log: the agent drafts any needed entry in `ai/decisions.md` and tells you which one it added. Read it, correct it, and make sure it states real options and reasons, before you commit.
8. Commit with a one-line message. If Claude Code asks you to approve a commit because `ai/decisions.md` is not staged, either add the entry or approve it if no decision was made.
9. Commit and push your transcripts before opening the PR, and again before the merge:

   ```bash
   git add ai/transcripts/<username>
   git commit -m "add transcripts"
   git push
   ```

10. The agent gives you steps to verify the work (run the tests, read the diff, click through the app). Do them, then tell the agent what you checked. It writes "Human verification" from your answer, pushes and opens the PR against the team repo with all six template sections filled in. Claude Code still asks you to approve `git push` and `gh pr create`. By hand, the command is:

   ```bash
   gh pr create --repo software-students-fall2026/final-project-goodTeam --base main
   ```

   For a stacked PR, use the branch below it as `--base`.

11. A teammate reviews it (see below). Fix what they find.
12. Merge with a merge commit, not squash. Merge only when the supervising teammate asks; the permission rules block `gh pr merge`, so they run it themselves.
13. Add anything notable to `ai/report-notes.md` (decisions go in `ai/decisions.md` as you go).

## Writing good prompts

- Refer to the issue by number, and say what done looks like.
- Ask for a plan first.
- One task per session.
- Say which files the agent may touch, and which it must not.
- Never paste secrets.
- If the agent is going the wrong way, stop it and say why. Real corrections are part of what is graded, so do not skip them.

## Using the review agents

Both agents live in `.claude/agents/` and only draft; you decide what to post. They are read-only because of their instructions and the permission rules, not because their Bash access is restricted, so watch what they do.

When to use each:

- `test-auditor`: after the tests are written and before opening the PR. Note the results, and what you did about them, under "Human verification" in the PR.
- `pr-reviewer`: by a teammate reviewing someone else's PR, on their own computer with the PR branch checked out.

- `pr-reviewer`: in Claude Code, ask "Use the pr-reviewer agent on PR 12". It asks you for your name, reads the PR with `gh pr view` and `gh pr diff`, and returns a draft review.
- `test-auditor`: "Use the test-auditor agent on `web-app/app/stats.py` and `web-app/tests/test_stats.py`". It runs the tests with coverage and lists tests that would pass on broken code, with breakages to try.

Rules:

- Reviews run on the reviewer's own computer under the reviewer's own `gh` login, never the author's.
- The reviewer decides which findings to pass on and checks the code themselves. They post the review, or ask their agent to post it under their login. It must say it is AI-generated and name the supervising teammate, say what the reviewer checked themselves, and link the review transcripts (commit and push your transcripts first).
- No one approves their own PR or their own agents' PR, personally or through their agents.
- An agent approves or merges only when the supervising teammate explicitly asks and the PR is by a different teammate. Claude Code blocks `gh pr review --approve` and `gh pr merge`, so the teammate runs those commands (type `! gh pr ...` in Claude Code).

## Guardrails

From `.claude/settings.json` and `.claude/hooks/guard-git.py`:

| What | Result | Why |
| --- | --- | --- |
| Reading `.env` files | Blocked | Secrets stay away from agents |
| `git rebase`, force push, `git commit --amend`, skipping hooks, changing `core.hooksPath` | Blocked | Course conventions; keeps history and hooks intact |
| Editing `.automations/`, `.github/hooks/`, `.codex/`, `.cursor/`, `.githooks/`, `ai/transcripts/` | Blocked | The instructor's records |
| `gh pr merge`, `gh pr review --approve`, `gh repo delete`, `gh issue delete`, `gh project delete` | Blocked | Agents never run these. The human approves and merges; no deletions |
| `git commit`, `push`, `merge` while on `main`/`master`, or a push targeting them | Blocked by the guard hook | Feature-branch workflow |
| `git commit` with dependency, config, CI or newly added `*/app/` files staged and no `ai/decisions.md` | Asks you first (guard hook) | Decisions must reach the decision log |
| `git push`, `gh pr create`, `gh issue create`, `gh label create`, `gh project ...`, `gh api ...` | Asks you first | Anything that leaves your computer |
| `pytest`, `black`, `pylint`, `docker compose`, `git status`, `git diff`, `git log` | Allowed | Everyday checks |

If something is blocked, never work around it. Ask the team.

Limits: the guard only checks the branch when the command starts, so a single command like `git checkout main && git commit` slips through, and the `.env` rules can be sidestepped with other commands. Branch protection on GitHub is the real backstop. The deny rules match the whole command text, so a command that merely mentions a blocked phrase (for example in a heredoc) is also blocked; write such files with the editor tool instead. The guard and rules only cover Claude Code, so Codex and Copilot users must follow `AGENTS.md` by hand. The decision-log check also only covers commits the agent makes: commits you type in your own terminal are not checked. It asks about files matching `requirements*.txt`, `Pipfile`, `Dockerfile*`, `docker-compose.yml`, `env.example`, anything under `.github/workflows/`, and newly added files under `*/app/`; commits that name paths (`git commit <file>`) are not inspected. To test the guard: `pytest .claude/hooks`.

## Only a human does these

- Approving and merging PRs.
- Entering secrets (Docker Hub, Digital Ocean) into GitHub Actions.
- Turning on branch protection.
- Writing `ai/report.md` and the individual reflections.
- Talking to teammates directly, not through agents.

## Evidence to leave behind

- All six PR sections, filled in honestly.
- Entries in `ai/decisions.md` for important decisions. The agent drafts them (see "Decision log" in `AGENTS.md`); you review each one before committing, and fix anything the agent guessed.
- Supervision cases in `ai/report-notes.md` (date, link, what you caught).
- Transcripts, pushed.
- Rough cost and time spent, for the report.

## If an agent seems to have been tricked or does something you did not ask for

Stop the session, tell the team, and record it in `ai/decisions.md`.

## Troubleshooting

| Problem | Try |
| --- | --- |
| No transcript files appear | Check `git config user.name`, run `python3 --version`, check `/hooks` lists `save-transcript.py`, and that you started Claude in the repo folder and trusted it |
| Commit rejected for a multi-line message | Use one line: `git commit -m "short message"` |
| Wrong `gh` account | `gh auth status`, then `gh auth switch` |
| Push blocked on `main` | Make a feature branch: `git switch -c <branch>` |
| Claude Code asks you to approve a commit with the reason "Staged changes touch dependencies, config, CI or structure..." | The guard saw dependency, config, CI or new `*/app/` files staged without `ai/decisions.md`. Add and stage a decision-log entry (the agent drafts it, you review), or approve if no decision was made |
| Hooks missing in `/hooks` | Start Claude in the repo root, trust the folder, make sure `disableAllHooks` is not set, restart Claude |

## Command cheat sheet

```bash
git config user.name
git config core.hooksPath                      # should print .githooks
gh auth status
gh auth switch
gh repo set-default software-students-fall2026/final-project-goodTeam
git switch main && git pull && git switch -c <branch>
cd web-app && pytest && pylint --recursive=y . && black --check .
git add ai/transcripts/<username> && git commit -m "add transcripts" && git push
gh pr create --repo software-students-fall2026/final-project-goodTeam --base main
gh pr view <number> --repo software-students-fall2026/final-project-goodTeam
gh pr diff <number> --repo software-students-fall2026/final-project-goodTeam
```
