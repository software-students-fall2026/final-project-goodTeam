@AGENTS.md

## Claude Code notes

- Start in plan mode for any change over a few lines, and wait for the human to approve the plan.
- Show the diff to the human before committing.
- At the end of each task, apply the "Decision log" rule in `AGENTS.md` before suggesting a commit.
- Use the `pr-reviewer` and `test-auditor` agents in `.claude/agents/` for reviews; they only draft, the human posts.
