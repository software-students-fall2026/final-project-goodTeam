@AGENTS.md

## Claude Code notes

- Start in plan mode for any change over a few lines, and wait for the human to approve the plan.
- Show the diff to the human before committing.
- At the end of each task, apply the "Decision log" rule in `AGENTS.md` before suggesting a commit.
- Use the `pr-reviewer` and `test-auditor` agents in `.claude/agents/` for reviews; they only draft. The supervising teammate decides what to post and may ask the main agent to post it under their login (see Reviews in `AGENTS.md`).
