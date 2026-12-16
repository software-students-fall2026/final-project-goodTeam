# Report notes

Notes for the humans who will write `ai/report.md`. The final report must be written by the team, not by an AI. Fill these in as you work, not at the end.

## 1. Setup
- UIYrj: Claude Code in the PyCharm plugin (CLI underneath), Claude Pro plan, Opus 5.5.

## 2. Agents

## 3. Workflow

## 4. Skills, hooks, and integrations

## 5. Guardrails

## 6. Key decisions

## 7. Supervision in practice

### Supervision cases

| Date | PR or transcript link | What the human caught or changed |
| ---- | --------------------- | -------------------------------- |
| 2026-12-15 | [#35](https://github.com/software-students-fall2026/final-project-goodTeam/pull/35) | UIYrj filtered the pr-reviewer agent's findings: dropped owner_id (already decided in #33) and CSRF (stretch goal), and downgraded the AGENTS.md finding from must-fix to a question. Ran the tests locally (92 passed, 100% coverage). |
| 2026-12-15 | [#46](https://github.com/software-students-fall2026/final-project-goodTeam/pull/46) | Agent's tests had 100% coverage but missed an off-by-one in `format_duration`. UIYrj asked for boundary tests (59s, 60s, 1h, 1d) and had Claude change `>=` to `>` to prove them: 4 tests failed. |
| 2026-12-15 | [#46](https://github.com/software-students-fall2026/final-project-goodTeam/pull/46) | Test-auditor found 7 breakages the tests missed. UIYrj kept 4 and skipped 2 with reasons. UIYrj also caught that Python's `round()` rounds ties to even, chose half-up, and rejected an unreadable integer formula in favour of a `Decimal` helper. |
| 2026-12-15 | [#46](https://github.com/software-students-fall2026/final-project-goodTeam/pull/46) | UIYrj accidentally approved the plan in auto mode, stopped Claude, switched back to manual approval and reviewed the full diff. |
| 2026-12-15 | [#47](https://github.com/software-students-fall2026/final-project-goodTeam/pull/47) | URL link safety relied on C's validator, which nothing called yet. UIYrj had a backstop added in `detail.html`. Also caught a fixed "Last 20 checks" heading and a test that couldn't tell which time window the average used. |
| 2026-12-15 | [#50](https://github.com/software-students-fall2026/final-project-goodTeam/pull/50) | The agent wrongly assumed the worker wasn't adding checks; UIYrj checked the worker logs. Also caught overlapping chart labels on narrow screens in a phone-size browser test. |
| 2026-12-15 | [#52](https://github.com/software-students-fall2026/final-project-goodTeam/pull/52) | Live outage test by hand: three 503 checks opened an incident at the 3rd failure, and recovery closed it. |

## 8. Evaluation

## 9. Insights

## 10. Individual reflections

### Ryan (UIYrj)
I was responsible for Workstream D: the stats functions, the detail page and API, the response-time chart, and the demo page for simulating outages. With Claude Code, I usually started in Plan Mode to discuss the design, then reviewed each code change and the tests myself, and checked the results in the browser and with Docker.

What surprised me most was that 100% test coverage can still miss bugs. The original tests didn't check boundary conditions, so I had Claude add boundary tests and temporarily change >= to >, which made four tests fail. I also found that some issues raised by the review and test-auditor agents didn't fit our project, so I had to judge them myself. One mistake I made was approving a plan in Auto Mode, which let Claude edit files without asking me first. That showed me how much permission settings matter.

Next time, I'll focus on whether tests are actually effective, not just on coverage. AI made development much faster, but it can't replace my own judgment or my responsibility for the final code.