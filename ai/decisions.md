# Decision log

Add to this file as decisions are made, not at the end. One section per decision, with:

- **Date and who:** when it was decided and by whom.
- **What and why:** what was decided and the problem it solved.
- **Options considered:** the alternatives.
- **Why this one:** the reason it won.
- **Source:** where the facts come from (file, prompt or answer), so others can check them.

Entries below were seeded on 2026-12-09 by sanay-d-nyu with Claude Code (claude-sonnet-5-5) from the setup prompt, answers to Claude Code's questions, and the merged scaffold. Where the sources do not say who took part in a decision or what alternatives were weighed, the entry says so rather than guessing.

---

## Chose Claude Code as our AI tool

- **Date and who:** 2026-12-09, sanay-d-nyu (the team's other members are not recorded as taking part).
- **What and why:** Claude Code is the AI tool for the project, on the Claude Pro plan, with Sonnet 5.5 (`claude-sonnet-5-5`) in the session that wrote this setup. The team chose it because it already had access.
- **Options considered:** None. No other tool (such as Copilot or Codex) was considered.
- **Why this one:** Already had access.
- **Source:** sanay-d-nyu's answers to Claude Code's questions on 2026-12-09.

## Chose PulseCheck over SplitTab and StudyDeck

- **Date and who:** 2026-12-09; the setup prompt does not record who decided.
- **What and why:** Build PulseCheck, a website uptime monitor.
- **Options considered:** SplitTab (shared expenses), StudyDeck (flashcards).
- **Why this one:** Doable in about 9 days, has two real subsystems (a web app and a background worker), and needs no outside services.
- **Source:** setup prompt; `docs/implementation-plan.md`.

## Architecture: web-app + worker + MongoDB

- **Date and who:** 2026-12-09; recorded in `docs/implementation-plan.md` section 1, which does not name who decided.
- **What and why:** Two custom Python services, `web-app` and `worker`, plus MongoDB. They talk only through MongoDB, so the data model is the contract between them and neither side blocks the other. The scaffold's `api/` becomes `worker/` in task A1.
- **Options considered:** Not recorded in the sources.
- **Why this one:** Satisfies the three-subsystem rule with MongoDB, and lets the worker and web app be built and tested independently (`docs/implementation-plan.md`, `docs/work-division.md`).
- **Source:** `docs/implementation-plan.md` section 1 and 3.

## Scaffold choices (verified in the merged code)

- **Date and who:** scaffold merged in pull request #1 (`sanay/scaffold`); the sources do not record who made each choice.
- **What:**
  - Python 3.12 and Flask with gunicorn (`.github/workflows/api.yml`, `api/requirements.txt`).
  - `pytest` with `mongomock` and `--cov-fail-under=80` (`api/pytest.ini`, `web-app/pytest.ini`, `api/requirements-dev.txt`).
  - `black` and `pylint`, pinned, run in a separate workflow (`.github/workflows/lint.yml`, `api/requirements-dev.txt`).
  - The database connection is one `MONGO_URI` in `.env`, with the Mongo container's own credentials alongside it; `env.example` is committed (`env.example`, `docker-compose.yml`).
  - Only the web app's port is published by Compose (`docker-compose.yml`).
  - One workflow per service, `api.yml` and `web-app.yml`. Each tests and builds on every push and pull request to `main`/`master`, and on pushes only pushes the image to Docker Hub and deploys by SSH (`.github/workflows/api.yml`).
- **Options considered:** Not recorded in the sources.
- **Why:** The course requires 80% coverage, a workflow per subsystem, Docker Hub images and a Digital Ocean deploy (`instructions-agentic.md`); these choices implement that.

## Deployment: Digital Ocean Droplet with Docker Compose

- **Date and who:** 2026-12-09; the setup prompt does not record who decided.
- **What and why:** Run on a Droplet with Docker Compose. Deploys use `flock` so two services never deploy at the same time (`.github/workflows/api.yml`).
- **Options considered:** Digital Ocean App Platform.
- **Why this one:** A Droplet can also host the Mongo container.
- **Source:** setup prompt; `.github/workflows/api.yml`.

## Pull requests merge with a merge commit; commit messages are one line

- **Date and who:** 2026-12-09, from `docs/implementation-plan.md` section 6 and `docs/work-division.md` section 8.
- **What and why:** Merge with a merge commit, not squash, so commit counts are kept. Commit messages are one line; the `commit-msg` hook enforces this (`.githooks/commit-msg`, `instructions-agentic.md`).
- **Options considered:** Squash merge.
- **Why this one:** Squash would collapse commits, which the plan wants to keep.

## Use the `gh` CLI, not a GitHub MCP server

- **Date and who:** 2026-12-09, sanay-d-nyu (setup prompt).
- **What and why:** Agents use `gh` for GitHub tasks.
- **Options considered:** A GitHub MCP server.
- **Why this one:** No extra token to manage.
- **Source:** setup prompt.

## Guardrails: permission rules, guard hook, and branch protection

- **Date and who:** 2026-12-09, sanay-d-nyu with Claude Code.
- **What and why:** `.claude/settings.json` denies reading `.env`, rebasing, force pushes, amending, `--no-verify`, changing `core.hooksPath`, editing the instructor's automation folders and `ai/transcripts/`, merging or approving pull requests, and deleting repos, issues or projects. It asks before `git push`, `gh pr create`, `gh issue create`, `gh label create`, `gh project` and `gh api`. `.claude/hooks/guard-git.py` blocks `git commit`, `push` and `merge` on `main`/`master` and any push that targets them. Commit trailers are turned off with the `attribution` setting.
- **Options considered:** Instructions alone in `AGENTS.md`.
- **Why this one:** Instructions can be ignored or overridden; rules the tool enforces are stronger. These only cover Claude Code and can miss tricks (for example `git checkout main && git commit` in one command), so branch protection on GitHub is also needed to stop direct pushes to `main`. Only someone with admin rights can turn it on.
- **Source:** `.claude/settings.json`, `.claude/hooks/guard-git.py`.

## Review agents: `pr-reviewer` and `test-auditor`

- **Date and who:** 2026-12-09, sanay-d-nyu with Claude Code.
- **What and why:** Two read-only agents in `.claude/agents/`. They draft findings; the human decides what to pass on and posts the review under their own login.
- **Options considered:** Agents that post reviews themselves.
- **Why this one:** The course makes the human answer for every review and forbids unsupervised review agents (`instructions-agentic.md`, "Pull request reviews").

## Work split: four workstreams, one issue per pull request

- **Date and who:** 2026-12-09; recorded in `docs/work-division.md`, which does not name who decided.
- **What and why:** Workstreams A Worker, B Foundation, C Monitors and D Insights own separate files, so merge conflicts are rare and each person supervises their own agents. Each pull request is one GitHub issue.
- **Options considered:** Not recorded in the sources.
- **Why this one:** Each workstream can be tested alone using `mongomock` (`docs/work-division.md` section 1).

## Disclosure: the scaffold was not recorded

- **Date and who:** 2026-12-09, sanay-d-nyu.
- **What:** The initial scaffold (the first pull request, #1) was written with Claude Code outside this repository, so the transcript hooks did not record it. There are no transcripts for it.
- **Source:** setup prompt.

## Decision-log keeping: agents draft entries, the guard asks before risky commits

- **Date and who:** 2026-12-09, sanay-d-nyu (supervising) with Claude Code (claude-sonnet-5-5). The agent proposed the implementation details and the human approved them.
- **What and why:** Agents must append an entry to `ai/decisions.md` themselves after making or proposing a major change or decision (rule in the "Decision log" section of `AGENTS.md`, with a reminder in `CLAUDE.md` and a checkbox in `.github/pull_request_template.md`). The human reviews each entry before committing. `.claude/hooks/guard-git.py` also asks the human before a `git commit` that stages `requirements*.txt`, `Pipfile`, `Dockerfile*`, `docker-compose.yml`, `env.example`, anything under `.github/workflows/` or a newly added file under `*/app/` when `ai/decisions.md` is not staged. The course requires architecture and technology decisions to be logged whether they come from the human or from an agent.
- **Options considered:** (1) The rule in `AGENTS.md` only. (2) The rule plus a hook that blocks such commits, with a `DECISIONS_OK=1` prefix to pass; this was the first design. (3) The rule plus a hook that asks the human (chosen). Also decided with the human: `git commit -a` counts modified tracked files, and the hook has committed tests (`.claude/hooks/test_guard_git.py`).
- **Why this one:** The human changed the design from a block with a bypass to an "ask" so the human is prompted instead of the agent being able to bypass the check itself. The human did not give further reasons. The hook only covers Claude Code and only commits the agent makes, so the rule in `AGENTS.md` remains the main control.

## Run the guard hook tests in GitHub Actions

- **Date and who:** 2026-12-09, sanay-d-nyu (supervising) with Claude Code (claude-sonnet-5-5). The agent proposed it and the human approved it.
- **What and why:** A new workflow, `.github/workflows/hooks.yml`, runs `pytest .claude/hooks` on every push and pull request to `main`/`master`, so a later edit to `.claude/hooks/guard-git.py` cannot silently break the guard or the decision-log check. It is separate from the two service workflows because the hook is not a service: it does not build an image, push to Docker Hub or deploy.
- **Options considered:** Leave the tests as a local command only; add a step to `lint.yml`; a separate workflow (chosen). The agent's stated reason for the separate workflow is the one above. No reason was recorded for rejecting the `lint.yml` step beyond that the hook is not a service.
- **Why this one:** The tests were not run by any workflow before this. The workflow installs only `pytest` and uses Python 3.12 like the other workflows. It does not run `black` or `pylint` on the hook files (the tests' fixtures would need a pylint exception).

## Monitor database logic in `monitor_store.py`

- **Date and who:** 2026-12-14, jialiangcao (supervising) with Claude Code (claude-opus-5-5). The agent proposed the module and its functions and the human approved the plan; the three behaviour choices below were the human's answers to the agent's questions.
- **What and why:** The database work for C2–C4 (create with the limit of 5, edit, pause and resume, delete with its checks and incidents) lives in `web-app/app/monitor_store.py` as plain functions that take `database`, `owner_id` and, where needed, `now`. Every write filters on both the monitor's `_id` and `owner_id`, and only the four form fields are copied from the form. The routes in `monitors.py` will call these once B1 is merged.
- **Options considered:** (1) Write the logic inside the routes in `monitors.py`. (2) A separate module (chosen). For editing: reset `next_check_at` to now, or keep the existing schedule (chosen). For resuming: only clear `paused`, or also set `next_check_at` to now (chosen). For `owner_id`: store the session's string, or an `ObjectId` like `users._id` (chosen).
- **Why this one:** A separate module can be written and tested with `mongomock` now, without waiting for B1's skeleton, and keeps the routes short; this was the agent's reason, approved by the human. Editing keeps the schedule because, in jialiangcao's words, resetting it is "like setting an alarm for the future and it going off instantly". Resuming checks right away and `owner_id` is an `ObjectId`: the human chose the agent's recommended options (fresh status on the dashboard soon after resuming; the same type as `users._id`) without giving further reasons. The `owner_id` type still needs confirming with sanay-d-nyu, since B1's `owned_monitor_or_404` compares against it.
- **Source:** jialiangcao's answers and plan approval in this Claude Code session (issues #15, #16, #17).

## Monitor form validation in its own module

- **Date and who:** 2026-12-14, jialiangcao (supervising) with Claude Code (claude-opus-5-5). The human made the decision; the agent proposed the function's shape and the human approved it.
- **What and why:** `validate_monitor_form` lives in `web-app/app/monitor_form.py`, not in `monitors.py`. It takes the form's fields under the data-model names (`name`, `url`, `interval_seconds`, `expected_status`) and returns `(cleaned, errors)`, with one message per invalid field. A blank expected status becomes 200, the design's default.
- **Options considered:** (1) Put it in `monitors.py`, as `docs/work-division.md` section 5 says. (2) Its own module (chosen).
- **Why this one:** It separates validation from the routes, and it avoids a conflict with B1, which creates `monitors.py` and is not merged yet.
- **Source:** jialiangcao's answers in this Claude Code session (issue #14).

## Do A1 (rename api to worker) ourselves, as its own pull request before B1

- **Date and who:** 2026-12-15, sanay-d-nyu (decided) with Claude Code (claude-sonnet-5-5), which proposed the plan.
- **What and why:** The agent working on workstream B also does task A1 (issue #2): rename `api/` to `worker/`, rename the workflow, and add `SECRET_KEY` and `ALLOW_PRIVATE_TARGETS` to compose and `env.example`. The B1 skeleton needs `SECRET_KEY` to be passed to the web app, and A1 had not been started. This crosses the "do not edit another workstream's files" rule in `AGENTS.md` only because the human told the agent to.
- **Options considered:** Wait for workstream A to do A1; make A1 the first commits of the B1 branch; a separate pull request (chosen, recommended by the agent). The human's request was "include it as a commit or something before B1" and the human approved the plan with the separate pull request.
- **Why this one:** The agent's reason: the rename is mechanical and easy to review on its own. The human did not give a reason for taking A1 over beyond B1 needing it. The sources do not say whether the owner of workstream A agrees.
- **Source:** the human's request in the session on 2026-12-15; `docs/work-division.md` section 3 (A1).

## Worker placeholder that idles until A6

- **Date and who:** 2026-12-15, Claude Code (claude-sonnet-5-5) proposed it in the plan; sanay-d-nyu approved the plan.
- **What and why:** `worker/app/main.py` gets a `main()` that waits and exits on SIGTERM or SIGINT, run by `python -m app.main`. Task A1 requires that command in the Dockerfile, but the placeholder code only defines a Flask app, so the container would start, exit at once and restart in a loop under compose until A6 writes the real loop.
- **Options considered:** Leave the placeholder and accept the restart loop; add a small idle entry point (chosen). The sources record no others.
- **Why this one:** The agent's reason: compose and the workflow stay healthy with the placeholder. A6 replaces `main()`.
- **Source:** `docs/work-division.md` (A1, A6); `worker/Dockerfile`.

## Require SECRET_KEY, with compose refusing to start without it

- **Date and who:** 2026-12-15, sanay-d-nyu chose among options the agent listed; Claude Code (claude-sonnet-5-5) implemented it.
- **What and why:** `docker-compose.yml` passes `SECRET_KEY: ${SECRET_KEY:?set SECRET_KEY in .env}` to the web app, so the stack fails to start with a clear message when it is unset. `env.example` has the dummy value `change-me`. The web app (task B1) will also fail fast without it. The Droplet's `.env` needs a real value before the web app is deployed.
- **Options considered:** Require it and land A1 first (chosen); require it and let B1 add the compose line; use a random per-process key when unset, with a warning. The human picked the first option and gave no further reason.
- **Why this one:** Chosen by the human. The agent noted that the fallback hides a missing key and that sessions would reset on restart.
- **Source:** the human's answer to the agent's question on 2026-12-15.

## Worker address validation lives in `checker.py` and reports DNS failures separately

- **Date and who:** 2026-12-15, Claude Code (claude-opus-5-5) proposed it and wrote the code; yifei (supervising) approved the plan for A2. The DNS behaviour below was the agent's choice while coding and was not part of that plan.
- **What and why:** New module `worker/app/checker.py` with `is_public_host(host)`. It refuses a host if any of its addresses is not public, so the worker cannot be used to reach internal addresses. `ALLOW_PRIVATE_TARGETS=true` turns the check off; any other value leaves it on. A failed DNS lookup raises `socket.gaierror` instead of returning `False`.
- **Options considered:** For a failed lookup: return `False`, or let the error through (chosen). The module, the rule and the flag come from the existing plan; no alternatives to them were weighed here.
- **Why this one:** The agent's reason: `check_url` (A3) can then show "DNS failure" and "blocked address" as different errors.
- **Source:** `docs/implementation-plan.md` section 4, step 3; `docs/work-division.md` (A2).

## Worker HTTP check uses `requests`, validates the normalised URL and shares one timeout

- **Date and who:** 2026-12-15, Claude Code (claude-opus-5-5) proposed it and wrote the code; yifei (supervising) approved adding `requests` to the worker in the plan for A2–A6. The URL handling and the shared timeout were the agent's choices while coding and were not part of that plan.
- **What and why:** `check_url` in `worker/app/checker.py` uses `requests` (new in `worker/requirements.txt`, same version range as the web app). It validates the URL after `requests` has normalised it. The 10 second timeout is a budget shared by all redirects, not 10 seconds for each one.
- **Options considered:** For validation: check the URL as typed, or the normalised one (chosen). For the timeout: 10 seconds per hop, or one shared budget (chosen). `requests` comes from the existing plan; no other HTTP library was weighed here.
- **Why this one:** The agent's reasons: `urlsplit` and `requests` read an address such as `http://127.0.0.1\@example.com/` as different hosts, so checking the typed URL would let it reach an internal address. Checks run one after another, so a slow chain of redirects would hold up every other monitor.
- **Source:** `docs/implementation-plan.md` section 1 and section 4, step 3; `docs/work-division.md` (A3); `worker/tests/test_check_url.py`.

## Stack the pull requests on each other

- **Date and who:** 2026-12-15, sanay-d-nyu (decided); Claude Code (claude-sonnet-5-5) described the consequences.
- **What and why:** Workstream B and A1 go up as six pull requests in a chain: `a1-rename-worker`, `b1-skeleton`, `b2-accounts`, `b3-b4-styling-errors`, `b5-seed`, `b6-readme`. Each branch is created from the one before, and each pull request's base is the previous branch. GitHub then shows only that pull request's own changes.
- **Options considered:** Every pull request branching from `main` and waiting for the previous one to merge (the earlier plan, with B2 and B5 in parallel); stacking (chosen).
- **Why this one:** The human's request; no reason was given beyond the series being obvious on GitHub. Consequences the agent pointed out: merge bottom to top with merge commits (no rebase); `web-app.yml` and `worker.yml` only run on pull requests into `main`, so the upper pull requests get only `lint.yml` and `hooks.yml` until they are retargeted; `AGENTS.md` says `--base main`, which does not apply to stacked pull requests.

## Web app skeleton: shared helpers and test fixtures (B1)

- **Date and who:** 2026-12-15, Claude Code (claude-sonnet-5-5) proposed and wrote it; sanay-d-nyu approved the plan in `docs/work-division.md` terms but has not yet reviewed the code. These choices are the agent's.
- **What and why:** `web-app/app/common.py` has the shared helpers named in `docs/work-division.md`. Choices the work-division text did not fix:
  - `utcnow()` returns a naive UTC datetime, because Mongo and `mongomock` return naive datetimes and comparing naive with aware ones raises an error.
  - `monitors.owner_id` is the user's `_id` ObjectId (not the string in the session), and `owned_monitor_or_404` queries by it. Workstream C must store `owner_id` the same way.
  - `login_required` redirects to the literal path `/login`, and the nav in `base.html` uses literal paths, so the skeleton does not fail while the routes do not exist yet.
  - `login(client, database)` is provided as a pytest fixture that returns the function, so other tests do not import from `conftest.py`.
  - `create_app` fails fast without `SECRET_KEY` (see the earlier decision), and `get_database()` in `main.py` is renamed `connect_database()` because `common.get_database()` now has the contract name.
- **Options considered:** The agent did not weigh other designs in detail; the sources record none.
- **Why this one:** Follows the contract in `docs/work-division.md` section 2 and keeps the skeleton importable before the other blueprints exist.
- **Source:** `docs/work-division.md` section 2; `docs/implementation-plan.md` section 3.

## Remove `requests` from the web app

- **Date and who:** 2026-12-15, Claude Code (claude-sonnet-5-5), within the plan the human approved.
- **What and why:** `requests` is dropped from `web-app/requirements.txt`. It was only used to post items to the old `api` service, which is gone.
- **Options considered:** Keep it in case it is needed later (rejected: unused dependencies; the worker, not the web app, makes HTTP checks).
- **Why this one:** Nothing in `web-app/app` or its tests imports it any more (checked with `grep -rn requests app tests`).

## Pull request flow: the human confirms verification, then the agent opens the pull request

- **Date and who:** 2026-12-15, sanay-d-nyu (decided) with Claude Code (claude-sonnet-5-5).
- **What and why:** Before opening a pull request, the agent gives the human steps to verify the work and waits for them to say they have done it. The agent then writes the "Human verification" section from what the human says they checked, pushes and opens the pull request without asking again in chat (the permission prompts remain). The agent may also commit the human's transcript files, but never edits them. The human found it pointless to complete a checklist and then restate it in the pull request.
- **Options considered:** Leave "Human verification" as `TODO` for the human to fill in (the earlier practice); remove the section (the human's first instruction; the agent pointed out that `instructions-agentic.md` lines 141–148 require it, so it was not removed); keep it and fill it from the human's confirmation (chosen by the human).
- **Why this one:** It keeps the course-required section while sparing the human from writing it twice. The wording of the section is the agent's, from the human's own account.
- **Source:** the human's messages on 2026-12-15; `instructions-agentic.md` lines 141–148.

## Accounts design (B2)

- **Date and who:** 2026-12-15, Claude Code (claude-sonnet-5-5) proposed and wrote it; sanay-d-nyu approved the plan (accounts per `docs/implementation-plan.md` step 7) but has not yet reviewed the code. The choices below not in that plan are the agent's.
- **What and why:**
  - Rules from the plan: username 3–30 letters, digits or underscores; password at least 8 characters; hashing with `werkzeug.security`; one generic login error; logout by POST only.
  - Usernames are matched exactly, so `Sam` and `sam` are different users. This matches the unique index on `users.username`.
  - Logging in or registering calls `session.clear()` first, so nothing from an earlier session carries over.
  - For an unknown username the login still checks the password against a fixed dummy hash, so the response time does not reveal whether the user exists.
  - `SESSION_COOKIE_SAMESITE = "Lax"` is set so browsers do not send the session cookie on cross-site form posts. This is the only CSRF protection; full CSRF tokens are listed as a stretch goal in `docs/implementation-plan.md` step 16. The cookie is not `Secure` because the Droplet serves plain HTTP (a known limit in the plan).
  - The login form has no `next` redirect parameter, which avoids an open-redirect risk.
  - Failed sign-up and login return status 400 and 401 with the form shown again; the username is kept and the password is never sent back.
  - A sign-up race on the unique index is caught and shows the same "already taken" message.
- **Options considered:** The agent did not weigh other designs in detail; the sources record none. Not done: password maximum length, rate limiting, account lockout, email, and password reset (none are in the plan).
- **Why this one:** Follows the plan and keeps the scope small. The dashboard route does not exist until workstream C's pull request, so redirects to `/dashboard` return 404 until then.
- **Source:** `docs/implementation-plan.md` steps 6–7; `docs/work-division.md` B2.

## Form errors are red text above the field, not browser popups

- **Date and who:** 2026-12-15, sanay-d-nyu (requested and decided) with Claude Code (claude-sonnet-5-5), which designed and wrote it.
- **What and why:** On the register and login forms, errors appear as red text directly above the field they belong to, never as the browser's own validation bubble, a modal or any other popup. They appear only when the user presses the Register or Log in button, and each stays visible until that field is changed. The "Invalid username or password" message on the login form sits above the first field and clears when either field changes. Server-side errors (a taken username, a failed login) use the same elements and the same behaviour.
- **How:** The forms have `novalidate`, so the browser does not show its own bubbles. A small script, `web-app/app/static/form-errors.js`, checks the fields on submit using rules the server writes into `data-*` attributes (the same pattern, minimum length and messages that `auth.py` uses, so the two cannot drift apart). It blocks the submit, shows the text and focuses the first bad field. `input` events hide the matching error. Without JavaScript the form still posts and the server shows the same errors. Pressing Enter in a field also submits the form and shows the errors, because it is the same submit.
- **Options considered:** Keep the browser's own `required`/`minlength`/`pattern` bubbles (the first version, replaced at the human's request); custom text as built. The sources do not record other options. The human gave no reason beyond not wanting a popup.
- **Why this one:** It is what the human asked for. Consequences the agent noted: the browser-side check is not covered by the Python tests (they check the markup and the server errors only); the script was run against a fake page in Node and not committed, because CI has no JavaScript setup; and `static/style.css` now exists with only the `.error` and `[hidden]` rules, which task B3 will extend.
- **Source:** the human's request on 2026-12-15.

## Styling and error pages (B3 and B4)

- **Date and who:** 2026-12-15, Claude Code (claude-sonnet-5-5) proposed and wrote it; sanay-d-nyu approved the plan (B3 and B4 as one pull request, polish wanted) but has not yet reviewed the code. The choices below are the agent's.
- **What and why:**
  - `static/style.css` is plain CSS with no framework and no build step. It styles every class named in `docs/work-division.md` section 2 (`.card`, `.table`, `.btn`, `.btn-danger`, `.form-field`, `.error`, `.muted`, `.badge.up/.warning/.down/.paused/.pending`) so workstreams C and D can use them unchanged. It also styles the header, nav, flash messages, forms and error pages, and adds `.btn-secondary` and `.inline-form`.
  - Colours: blue primary, red for errors and danger, and soft green, amber, red, grey and indigo badges with dark text. Contrast was chosen by eye, not measured. There is no dark mode.
  - Responsive: one breakpoint at 640 px. Below it the header stacks and `.table` scrolls sideways instead of reflowing, because C's and D's table markup is not known.
  - `static/confirm.js` asks with the browser's confirm dialog before submitting any form that has `data-confirm`, as `docs/work-division.md` specifies. It is loaded on every page.
  - Error pages: `404.html`, `500.html` and, beyond the plan, `405.html`, so opening `/logout` by hand does not show the raw server text. They extend `base.html`. The 500 page renders even if the database is down, because the user lookup for the nav falls back to "logged out" on a Mongo error.
  - `_forms.html` has one `field_error` macro that register and login use, so every form shows its errors the same way.
- **Options considered:** The agent did not weigh a CSS framework or a table-reflow approach in detail; the sources record none. Rejected without further analysis: a dark theme, and a hand-written 500 page that avoids the base template.
- **Why this one:** Keeps the app free of new dependencies and satisfies the shared class-name contract. The 405 page was added because the plan says the whole flow should be usable without reading any raw error (`docs/implementation-plan.md` step 12).
- **Not covered by automated tests:** how the pages look, and `confirm.js` in a real browser. The script was run against a fake page in Node and not committed.
- **Source:** `docs/work-division.md` section 2 and B3, B4; `docs/implementation-plan.md` step 12.

## Dark mode, pill-shaped nav, modular CSS and centred forms (B3 follow-up)

- **Date and who:** 2026-12-15, sanay-d-nyu (requested all four changes) with Claude Code (claude-sonnet-5-5), which chose the techniques. The human asked for a dark mode that is easy to use in code, a prettier nav with rounded buttons and hover animations, CSS that is modular and easy to extend, and a fix for forms that were not centred.
- **What and why:**
  - **Dark mode:** every colour is a single token written `light-dark(light, dark)` in `css/tokens.css`. The page follows the system setting by default, and a nav button forces light or dark by setting `data-theme` on `<html>`, remembered in `localStorage` (`static/theme.js`, loaded in the `<head>` to avoid a flash). Tests fail if any module outside `tokens.css` hard-codes a colour or uses an undefined variable.
  - **Nav:** items are pill-shaped buttons with a resting background, a lift and tint on hover, a highlight for the current page (`aria-current`), a filled "Register" button, and no animation when the system asks for reduced motion.
  - **Modular CSS:** `style.css` imports `tokens`, `base`, `layout`, `nav`, `components` and `pages`. `docs/styling.md` explains how to add a colour, a module or a component.
  - **Centring bug:** `form.card` had a maximum width but no automatic side margins, so forms and their headings sat at the left edge of the page container, the same line as the logo. Cards and a new `.narrow` wrapper now centre themselves.
- **Options considered:** For dark mode, the agent considered two sets of variables (one under `@media (prefers-color-scheme: dark)` and one under `[data-theme="dark"]`) against `light-dark()` with `color-scheme`. It chose `light-dark()` because each colour is written once, with no copy to keep in step. The cost is that it needs a 2024 browser (Chrome 123, Safari 17.5, Firefox 120 or newer). The human did not choose between them. The sources record no other options.
- **Why this one:** One place to change a colour, and light and dark cannot drift apart. The agent looked at light and dark screenshots of the register page and a sample page at 1400 px and 360 px wide in headless Chrome (a throwaway preview server, not in the repo). The human has not yet looked at it in a browser.
- **Not covered by automated tests:** how it looks, and the toggle in a real browser. `theme.js` was run against a fake page in Node, not committed.
- **Source:** the human's request on 2026-12-15; `docs/styling.md`.

## Account settings page and hamburger menu (B2 and B3 follow-up)

- **Date and who:** 2026-12-15, sanay-d-nyu (asked for the page, the menu and "standard practices") with Claude Code (claude-sonnet-5-5), which proposed the design below. The human has not yet approved the choices marked "agent's choice".
- **What:**
  - **Menu:** only Dashboard and Demo stay in the top bar. A hamburger menu (a native `<details>` element, with `static/menu.js` for Escape and click-outside) holds Settings, the theme toggle and Log out, and for visitors Log in and Register.
  - **Settings page** (`app/account.py`, `templates/settings.html`, new routes `GET /settings`, `POST /settings/username`, `POST /settings/password`, login required): two forms. Changing the username or the password both require the current password. The username follows the registration rule and must differ from the current one. The new password follows the registration minimum (8), must differ from the current one, and must be typed twice (the match is checked by `data-match` in `form-errors.js` and again on the server). Errors appear above the field, as on the other forms.
  - **Password change signs out other devices** (agent's choice): the session stores a short fingerprint derived from the password hash, and `current_user()` treats a session whose fingerprint no longer matches as logged out. The session that made the change gets a fresh one. A username change does not sign anyone out. Sessions made before this change have no fingerprint, so those users log in once more. Users without a `password_hash` (the shared test `login` helper) skip the check, so C and D's tests are unaffected.
  - `start_session` moved from `auth.py` to `common.py` so both modules use it.
  - **New module:** the routes are in a new blueprint `account.py`, registered in `main.py` (a B file, so C and D are not affected), and listed in `docs/implementation-plan.md` and `docs/work-division.md`.
- **Options considered (agent's, none chosen by the human):** for signing out other devices, a `session_version` field on the user was rejected because it changes the data model, which needs the whole team's agreement; leaving other sessions valid was rejected because it is the opposite of what other auth systems do after a password change; the hash fingerprint needs no new field. For the menu, a custom button with JavaScript was rejected because `<details>` opens without any script.
- **No data model change:** `users` keeps `username`, `password_hash`, `created_at`.
- **Not done (and why it matters):** no email, so no password reset or email change; no rate limiting on the password prompts; no CSRF token, as in the rest of the app, which relies on `SameSite=Lax` (see the accounts entry). These are outside the course scope, and the project has no email service.
- **Checked:** unit tests (100% coverage), 17 hand-made breakages of the account code (the one that survived, an unscoped password update, got a new test), the two scripts run against a fake page in Node (not committed), and screenshots of the menu and settings page at 1000 and 360 px wide.
- **Source:** the human's request on 2026-12-15.

## Agent reviews allowed, matching the course rules (AGENTS.md)

- **Date and who:** 2026-12-15, sanay-d-nyu (asked for the change) with Claude Code (claude-sonnet-5-5), which wrote the wording. The human asked for the rules to match the course spec and said agent reviews are fine.
- **What:** `AGENTS.md` no longer says agents never approve or review. Agent reviews are allowed under the reviewer's own login, labelled AI-generated, with the supervising teammate named. An approving review needs the teammate's own note and the review-session transcript links. Agents approve or merge only when the supervising teammate explicitly asks and the PR is by a different teammate; no one approves their own or their own agents' PRs. `docs/developer_instructions.md` and `CLAUDE.md` say the same.
- **Not changed:** the permission rules in `.claude/settings.json` that block `gh pr merge` and `gh pr review --approve` (existing entries, which agents must not edit), and the read-only `pr-reviewer` and `test-auditor` agents. So an agent can post a review comment, but the human runs the approve and merge commands.
- **Options considered:** none were given by the human, and the agent did not offer any.
- **Source:** `instructions-agentic.md`, "Pull request reviews".

## Accepted risks in the worker's HTTP check: DNS rebinding and proxy variables (review of A3, PR #40)

- **Date and who:** 2026-12-15, sanay-d-nyu (reviewer of PR #40, accepted both risks) with Claude Code (claude-sonnet-5-5), whose review agent found them and which wrote this entry from the human's decision. The author of A3 is yeefeizhao.
- **What:** two weaknesses in `worker/app/checker.py` are accepted and left as they are.
  - **DNS rebinding:** `check_url` validates the hostname with `getaddrinfo`, and `requests` then resolves it again to connect. A hostname with a very short TTL could answer with a public address for the check and with a private one for the connection.
  - **Proxy variables:** `requests` honours `HTTP_PROXY` and `HTTPS_PROXY` (`trust_env` is on). If one were ever set in the worker container, connections would go through the proxy and the check would not see the real destination. `docker-compose.yml` sets none today.
- **Options considered:** the review agent listed mitigations: connect to the validated IP with a Host header or a custom adapter for the first, and a `Session` with `trust_env=False` for the second. The human chose to accept both. Their stated reason: the risk is acceptable for the scope of this app.
- **Why it matters:** with `ALLOW_PRIVATE_TARGETS` off, which is the setting for the deployed worker, these are the remaining ways a monitored URL could reach an internal address. Revisit both if the worker ever runs somewhere with a metadata service, a proxy or other internal services.
- **Source:** the review of PR #40 on 2026-12-15 and the human's decision in the same session.

## Worker incidents: start time, deleted monitors and one upsert

- **Date and who:** 2026-12-15, Claude Code (claude-opus-5-5) proposed it and wrote the code; yifei (supervising) approved discarding results for deleted monitors in the plan for A2–A6. The agent's first version only checked that the monitor existed at the start; yifei found in review that a delete partway through left orphans and asked for the second check and the cleanup. The start time and the upsert were the agent's choices while coding and were not part of that plan; yifei approved keeping the start time before the commit.
- **What and why:** New module `worker/app/incidents.py` with `record_result`. An incident's `started_at` is the time of the third failed check in a row, when the incident opens. If the monitor is already gone when `record_result` starts, nothing is stored. After writing, it looks for the monitor again and, if it is gone, deletes the check and any incident that this call created, so no checks or incidents are left without a monitor. This relies on `delete_monitor` in the web app deleting the monitor before its checks and incidents: a delete that comes after the second look then removes them itself. Opening an incident and updating its `last_error` are one upsert on the monitor's open incident.
- **Options considered:** For `started_at`: the third failure (chosen), or the first failure of the streak. For opening: look for an open incident and then insert, or one upsert (chosen). For deleted monitors: check only at the start (the first version), or check again after writing and clean up (chosen by yifei).
- **Why this one:** The agent's reasons: the plan says an incident "opens after 3 failed checks in a row" and the data model has no field for the first failure; the upsert needs one database call and adds no second incident when one is already open. The second look closes the gap yifei found, at the cost of one more small query per check. The cost of the start time is that incident durations leave out the time between the first and third failure.
- **Source:** `docs/implementation-plan.md` section 1, section 3 and section 4, step 4; `docs/work-division.md` (A4).

## Worker runner: schedule before checking, catch every error per monitor

- **Date and who:** 2026-12-15, Claude Code (claude-opus-5-5) proposed it and wrote the code; yifei (supervising) approved moving `next_check_at` forward when a monitor crashes in the plan for A2–A6. The other choices below were the agent's while coding and were not part of that plan.
- **What and why:** New module `worker/app/runner.py` with `run_once` and `ensure_indexes`. Each due monitor gets its new `next_check_at` before it is checked, not after. Any error in one monitor is logged with its id and the rest carry on; this needs a `pylint` exception for the broad `except`. `ensure_indexes` covers `monitors`, `checks` (with the 7-day expiry) and `incidents`, but not `users`. Due monitors are loaded once at the start of a round, so one that is paused or edited while it waits its turn is still checked once with its old settings; yifei accepted this after the agent pointed it out.
- **Options considered:** For scheduling: after the check, even if it fails, or before it (chosen). For errors: list the expected types, or catch all (chosen). For `users.username`: create it here too, or leave it to the web app (chosen). For changes during a round: reload each monitor just before checking it, or accept one check with old settings (chosen by yifei).
- **Why this one:** The agent's reasons: scheduling first means a crash cannot cause a retry every 10 seconds, and a user who resumes a monitor during its check does not have the new time overwritten. A list of error types could miss one and stop every other monitor. The web app already creates the `users` index and owns that collection.
- **Source:** `docs/implementation-plan.md` section 3 and section 4, step 5; `docs/work-division.md` (A5); `web-app/app/main.py`.

## Worker main loop: survive database errors, log by monitor id, remove `flask`

- **Date and who:** 2026-12-15, Claude Code (claude-opus-5-5) proposed it and wrote the code; yifei (supervising) approved removing `flask` from the worker in the plan for A2–A6. The other choices below were the agent's while coding and were not part of that plan.
- **What and why:** `worker/app/main.py` replaces the A1 placeholder with the real loop. A database error during a round is logged and the loop tries again 10 seconds later; a database error at startup still ends the process, and Compose restarts it. `process_monitor` in `worker/app/runner.py` logs one line per check with the monitor's id, not its name or URL. `flask` is removed from `worker/requirements.txt` because only the placeholder used it. On SIGTERM or SIGINT the worker finishes the current round and then exits.
- **Options considered:** For database errors: let the process end and rely on Compose to restart it, or log and retry (chosen). For the log line: include the URL, or only the id (chosen). For stopping: after the current round (chosen), or after the current check.
- **Why this one:** The agent's reasons: retrying rides out a short database restart without restarting the worker; a monitored URL can contain a password or token, which should not end up in logs; stopping after the round needs no change to `run_once`. The cost is that a round longer than Docker's 10 second stop limit is killed, which can lose the check in progress.
- **Source:** `docs/implementation-plan.md` section 4, step 5; `docs/work-division.md` (A6); `docker-compose.yml`.

## Starter data script (B5)

- **Date and who:** 2026-12-15, sanay-d-nyu (approved the plan and chose the password handling) with Claude Code (claude-sonnet-5-5), which designed the rest and wrote the code. The agent's choices not asked of the human are marked below.
- **What:** `web-app/app/seed.py`, run as `python -m app.seed [--with-history] [--password PW] [--flaky-url URL]`. It creates a demo user and four monitors, and with `--with-history` a day of fake checks and incidents. No data model change: every document uses the fields in `docs/implementation-plan.md` section 3.
- **Demo password:** the user is `demo` with the documented default password `demo-password-1`, and `--password` replaces it. The human chose this over printing a random password once, and over reading a new `DEMO_PASSWORD` environment variable. The tradeoff is that a seeded Droplet has a well-known account unless the run passes its own password.
- **Idempotency (agent's choice):** the user is found by `username`; a monitor is found by `(owner_id, name)`; history is added only to a monitor that has no checks. So a second run creates nothing, never changes a user's password and never overwrites a monitor the user edited. A deleted starter monitor comes back on the next run.
- **Monitors (agent's choice):** `Example` and `Python.org` (every 5 minutes), `Flaky demo page` (every minute) and `Always failing` (`https://httpbin.org/status/503`, every 5 minutes). Four, so the demo user stays under C's limit of five. They are created through `monitor_store.create_monitor`, so the limit and the starting fields follow C's code. A monitor beyond the limit is skipped and counted, not an error.
- **Flaky page address (agent's choice):** the default `http://web-app:5000/demo/flaky` works inside Docker Compose when `ALLOW_PRIVATE_TARGETS=true`. The deployed worker blocks private addresses, so the Droplet run passes `--flaky-url http://<droplet-ip>/demo/flaky`.
- **History (agent's choice):** 24 hours of checks at each monitor's interval, ending one interval before now, so nothing is near the 7-day TTL on `checks`. Example and Python.org always pass. The flaky page has one 20 minute outage six hours ago (a closed incident). The failing monitor fails every time and has one open incident. Response times come from a generator seeded with the monitor's name, so the same data comes back each run. `consecutive_failures` and `next_check_at` are set to match the last fake check. The fake error text is the worker's "Expected 200, got 503".
- **Options considered:** only the three password options above, from the human's question. The agent did not offer other options for the rest.
- **Known limits (from the test audit):** run `--with-history` before the worker is checking, or the worker's first real check can land first and the history is skipped, or the script can overwrite the worker's newer `consecutive_failures` and `next_check_at`. The worker is only an idle placeholder today. The writes are not atomic: a crash between inserting checks and updating the monitor is not repaired by a rerun, because the monitor already has checks. Two seeds run at the same moment could create duplicates. All three are accepted for a demo script, and deleting the demo user's monitors and checks resets it.
- **Not covered:** how the seeded data looks in the dashboard and charts, because those pages are C's and D's and are not merged yet.
- **Source:** issue #12; `docs/work-division.md` B5; `docs/implementation-plan.md` step 11.

## Stats functions: optional `now` for `format_duration`, duration format and status order (D1, issue #20)

- **Date and who:** 2026-12-15, UIYrj (asked for the `now` argument and chose the options below) with Claude Code (claude-opus-5-5), which proposed the options, the duration format and the status order. The human approved the plan.
- **What:**
  - **Contract change:** `format_duration(start, end, now=None)` gains an optional `now`, which extends `docs/work-division.md` section 2. When `end` is `None` (open incident), the duration runs up to `now`, or to `common.utcnow()` if `now` is not given. Calls with two arguments, as in the contract, still work.
  - **Format:** the two largest non-zero units, with whole seconds: `"42s"`, `"4m 12s"`, `"3h 5m"`, `"2d 4h"`. If the smaller unit is zero, it is dropped (`"5m"`, `"3h"`, `"2d"`). Zero or negative lengths give `"0s"`.
  - **Status order:** `paused`, then `down` (open incident), then `pending` (no check), then `up` or `warning` from the latest check's `ok`. So a paused monitor shows paused even with an open incident, and an open incident shows down even if the latest check succeeded.
  - `average_response` also skips successful checks whose `response_ms` is null, and rounds to whole milliseconds.
  - **Rounding:** `uptime_percent` and `average_response` round halves up (100.5 ms → 101, 6.25% → 6.3) through a small helper, `divide_half_up`, that uses `Decimal` with `ROUND_HALF_UP`. Python's `round()` rounds halves to even, so 100.5 gave 100 but 101.5 gave 102.
- **Options considered:** for an open incident without `now`, falling back to `utcnow()` or raising an error so that every caller must pass `now`. The human chose the fallback. For the format, the two largest units, always h/m/s with no days, or two units with no days. The human chose the two largest units. The status order was the agent's proposal; the human did not consider alternatives. For rounding, the human spotted the round-half-to-even behaviour and chose half up over keeping `round()`. The agent proposed an integer formula, `(2 * total + n) // (2 * n)`. The human rejected it in favour of a readable `Decimal` helper.
- **Why:** the human asked for `now` so that `format_duration` can measure an open incident. Half-up rounding is for consistency, and the `Decimal` helper is so the team can follow it.
- **Source:** issue #20, `docs/implementation-plan.md` ("Status shown for a monitor"), and the human's answers on 2026-12-15.

## Chart data endpoint and detail page (D2, D3, issues #21, #22)

- **Date and who:** 2026-12-15, UIYrj (approved the plan and chose the three options below) with Claude Code (claude-opus-5-5), which proposed the options and wrote the code. The choices marked "agent's choice" were not asked of the human.
- **What:**
  - `GET /api/monitors/<id>/checks` in `web-app/app/insights.py` returns `{checks: [{t, ok, ms}]}`, oldest first. `t` is UTC in whole seconds ending in `Z` (`2026-12-15T10:04:12Z`). `ms` is the check's `response_ms`, so it is `null` for a failed check. The window includes its start (`checked_at >= now - hours`).
  - **`hours`:** `1`, `24` or `168`. A request with no `hours` uses 24. Any other value present, including an empty one, gives 400. Ownership is checked first, so another user's monitor gives 404 even with a bad `hours`. A logged-out request gets the usual redirect to `/login`, not a JSON error (agent's choice: it reuses `login_required`).
  - `GET /monitors/<id>` renders `detail.html`: name, URL and status badge; 24 h uptime, 7 d uptime and average response; the 20 newest checks, newest first; every incident for the monitor, newest first, with its duration from `stats.format_duration` (open incidents measured up to now and shown as "ongoing").
  - **Agent's choices:** the average response covers the last 24 hours, like the dashboard in `docs/implementation-plan.md` step 9. The page loads 7 days of checks once and filters the last 24 hours from them in Python. The status comes from the newest check and the open incident through `stats.monitor_status`. An empty `<div id="response-chart" data-monitor-id="...">` is left for D4's chart. Times on the page are shown as `YYYY-MM-DD HH:MM:SS UTC`; D6 may change that.
- **Options considered:** missing `hours`: default to 24 (chosen) or 400. Time precision: whole seconds (chosen) or milliseconds. Incidents listed: all, newest first (chosen), only the last 7 days, or the latest 20.
- **Why (the human's reasons):** a default of 24 keeps D4's chart call simple; whole seconds are enough because checks are at least a minute apart; newest first puts an open incident at the top.
- **Later changes in the same task (asked for by the human):** the checks table is headed "Recent checks", since "Last 20" was wrong with fewer checks. A `.muted` note under the incidents says an outage starts after 3 failed checks in a row, because Ying found the durations looked short without it. The human asked whether a `javascript:` URL could reach the link on the page; the agent checked that `web-app/app/monitor_form.py` only accepts `http` and `https` (also with mixed case, tabs or a leading control character). Nothing calls that validator yet, because C's `monitors.py` is still empty, and the seed script's `--flaky-url` skips it.
- **Link backstop (asked for by the human, so the page does not depend on C's validator):** `is_web_url` in `insights.py` checks that the stored URL starts with `http://` or `https://`, ignoring case. Only then does `detail.html` make it a link; any other value, or a missing one, is shown as escaped plain text. The agent offered this after the URL check, and the human chose to add it.
- **Source:** issues #21 and #22; `docs/work-division.md` section 6 (D2, D3); `docs/implementation-plan.md` section 3, routes and step 10.

## Monitor pages: actions on the edit page, dashboard in a later pull request (C2–C4, issues #15–#17)

- **Date and who:** 2026-12-15, jialiangcao (chose the scope and the button placement, and approved the plan) with Claude Code (claude-opus-5-5), which proposed the options and wrote the code. The choices marked "agent's choice" were in the approved plan but were not asked as separate questions.
- **What:**
  - **Scope:** this pull request has the create, edit, pause and delete pages. The dashboard (C5) follows separately.
  - **Buttons:** Pause/Resume and Delete are on the edit page, below the form.
  - **Redirects (agent's choice):** creating, editing, pausing and resuming go to the monitor's detail page. Deleting goes to `/dashboard`, which is a 404 until C5 is merged.
  - **Limit (agent's choice):** a sixth monitor gives a 400 with a message above the form, which keeps what the user typed.
- **Options considered:** for the scope, C2–C4 only with the dashboard as the next pull request (the agent's recommendation), or both together. The human first chose both together, then asked to open the pull request once the C2–C4 pages were built and tested, before the dashboard was started. For the buttons, the edit page (chosen, recommended by the agent), the dashboard only, or the detail page.
- **Why:** A smaller pull request is easier to review properly and this way the concerns are seperated.
- **Source:** jialiangcao's answers and plan approval in this Claude Code session; `docs/work-division.md` section 5.

## Response-time chart (D4, D6, issues #23, #25)

- **Date and who:** 2026-12-15, UIYrj (set the scope, asked for no date adapter, approved the plan and chose the two options below) with Claude Code (claude-opus-5-5), which proposed the options and wrote the code. The choices marked "agent's choice" were not asked of the human.
- **What:**
  - **New dependency:** Chart.js 4.6.3 (the newest 4.x on 2026-12-15), UMD build from the jsDelivr CDN, pinned to that exact version with a Subresource Integrity hash (`sha384`) and `crossorigin="anonymous"`. It is loaded only in `detail.html`'s `scripts` block, so `base.html` (Sanay's) is unchanged and other pages do not load it.
  - `web-app/app/static/chart.js` reads `data-monitor-id` from `#response-chart`, fetches `/api/monitors/<id>/checks?hours=1|24|168` and draws response time as a line. Buttons for 1h / 24h / 7d reload it; 24h is the default.
  - **No date adapter (the human's request):** the x axis is a plain category axis with labels made from `t` in UTC (`HH:MM`, or `MM-DD HH:MM` for 7 days), to match the UTC times in the page's tables (agent's choice of format).
  - **Failed checks:** a second dataset puts a red marker at 0 ms for each failed check, and the response line breaks there. The tooltip says "Failed".
  - **Empty and error states (D6):** "No checks in this window" when the list is empty; "Could not load chart data." when the request or JSON fails (including a logged-out redirect); "Could not load the chart library." if the CDN script did not load or failed its SRI check (agent's choice of texts).
  - **Agent's choices:** a request counter so an older, slower response cannot replace a newer one; colours read from the CSS tokens (`--primary`, `--danger`, `--muted`, `--border`) through a probe element, because the tokens use `light-dark()`, which canvas cannot parse; the chart is redrawn when the theme toggle changes `data-theme`; points are hidden when there are more than 200 checks.
  - **Narrow screens (asked for by the human after labels overlapped):** the number of x-axis labels depends on the chart's width, about one per 80 px (120 px for the longer 7-day labels), between 2 and 8. It is recalculated when the chart resizes, and labels keep at least 16 px between them (agent's choice of numbers).
- **Options considered:** failure markers at 0 ms (chosen), on the line at the previous response time, or shaded background bands (needs a custom plugin). SRI on the CDN script (chosen) or a pinned URL only.
- **Why:** markers at 0 ms do not show a response time that was never measured. SRI makes the browser refuse a changed CDN file.
- **Not covered:** the rest of D6 (time formatting elsewhere on the page and other polish from using the seeded data). The page script has no unit tests, as issue #23 says; it is checked by hand in a browser.
- **Source:** issues #23 and #25; `docs/work-division.md` section 6 (D4, D6); `docs/implementation-plan.md` step 10.

## Dashboard (C5, C6, issues #18, #19)

- **Date and who:** 2026-12-15, jialiangcao (chose to combine C5 and C6 and approved the plan) with Claude Code (claude-opus-5-5), which proposed the options and wrote the code. The choices marked "agent's choice" were in the approved plan but were not asked as separate questions.
- **What:**
  - **Scope:** the dashboard and its C6 tests go in one pull request, stacked on the C2–C4 one (#49).
  - **Reuse (agent's choice):** `GET /dashboard` in `web-app/app/monitors.py` uses D's `stats.py` functions and `insights.checks_since`, so the dashboard and the detail page calculate their numbers the same way.
  - **Latest check (agent's choice):** it has its own query instead of being taken from the last 24 hours of checks, so a monitor paused for longer still shows when it was last checked. That makes three queries per monitor, with at most five monitors per user.
  - **Display (agent's choice):** monitors are listed oldest first. Missing numbers show "–", and a monitor with no checks shows "Never".
- **Options considered:** for the scope, C5 and C6 together (chosen, recommended by the agent), or C5 first and C6 as another pull request. No other options were offered for the rest.
- **Why:** the human gave no reason beyond choosing the option. The agent's reasons for recommending it: the dashboard is small, and the status tests belong with the code they check.
- **Source:** jialiangcao's answer and plan approval in this Claude Code session; `docs/work-division.md` section 5; `docs/implementation-plan.md` step 9.

## Flaky demo target (D5, issue #24)

- **Date and who:** 2026-12-15, UIYrj (set the requirements and scope, and approved the plan) with Claude Code (claude-opus-5-5), which proposed the plan and wrote the code. The choices marked "agent's choice" were in the approved plan but not asked of the human separately.
- **What:**
  - `web-app/app/demo.py`: `GET /demo/flaky` renders `demo.html` with status 200 when the demo is up and 503 when it is down. `POST /demo/flaky/toggle` flips the state, flashes "Demo page is now up/down." and redirects to `/demo/flaky` (post-redirect-get, agent's choice).
  - **State:** the single `demo_state` document `{name: "flaky", up: <bool>}`, from the data model in `docs/implementation-plan.md`; no data model change. Picking `name: "flaky"` as the key is the agent's choice. The toggle uses `update_one(..., upsert=True)`, so the first toggle creates the document.
  - **No document, or no `up` field, counts as up** (the human's requirement), so a fresh database serves 200 and the first toggle sets `up: false`.
  - **Access:** the GET needs no login, because the worker checks it without logging in (the human's requirement). The toggle needs login through `common.login_required`; a logged-out POST redirects to `/login` and changes nothing.
  - `demo.html` uses only existing classes (`card`, `badge up|down`, `btn`, `btn-danger`, `muted`). Logged-in users see one button ("Take it down" or "Bring it back up"); logged-out visitors see the state and a "Log in to switch it." link instead (agent's choice of texts).
- **Where the button lives:** on the demo page, as `docs/work-division.md` D5 says, not on the dashboard as `docs/implementation-plan.md` step 11 says. The human limited the task to `demo.py`, `demo.html`, the tests and this log, and the dashboard belongs to another workstream.
- **Source:** issue #24; `docs/work-division.md` section 6 (D5); `docs/implementation-plan.md` data model, routes and step 11.

## README structure (B6)

- **Date and who:** 2026-12-16, sanay-d-nyu (approved the plan, chose the four teammates and the Docker Hub account) with Claude Code (claude-sonnet-5-5), which drafted the text. Choices not marked as the human's were proposed by the agent.
- **What:** the README has CI badges for web-app, worker and lint; a plain-language description; the team as GitHub links with workstreams; how the parts fit together; links to both images on Docker Hub (account `sanaydaptardar`, the human's choice; the repositories are public); run, environment, starter data, test, deployment and known-limits sections; and links to `docs/` and `ai/`.
- **Secret files (agent's choice):** the README says the real `.env` goes to the admins by the due date and shows how to build it from `env.example`, with no real values in the file.
- **Not written:** `ai/report.md` must be written by the team, so the README links to it as still to be written.
- **Options considered:** the agent drafted the C and D sections from the plan while those pages were unmerged, then rewrote them from the merged code. It rejected describing unmerged features as shipped.
- **Source:** issue #13; `instructions-agentic.md` "Documentation"; `.github/workflows/*.yml` for badge and image names.

## Dashboard auto-refresh (#53)

- **Date and who:** 2026-12-16, sanay-d-nyu (suggested the feature, approved the plan, agreed to editing a workstream C file, and dropped #54) with Claude Code (claude-sonnet-5-5), which designed and wrote it. Choices not marked as the human's were proposed by the agent.
- **What:** `web-app/app/static/dashboard-refresh.js`, loaded only on the dashboard. Every 30 seconds it fetches `/dashboard`, parses the page and replaces the content of `#dashboard-content`. It pauses while the tab is hidden and refreshes once when the tab is visible again. A note shows "Updated N seconds ago". If a refresh fails, including a redirect to the login page after logging out, the old table stays and the note says the refresh failed. No new route and no data model change.
- **Human's choice:** a toggle for the demo page on the dashboard (#54) was planned and then dropped by the human, who said it does not make sense on the dashboard. The demo page keeps its own button.
- **Options considered (agent's):** polling the existing page, which won because it needs no new route and no new data format; a new JSON endpoint plus rebuilding the table in the browser, which would duplicate the dashboard template; WebSockets, which is more machinery than the app needs; and a meta refresh, which reloads the whole page and loses scroll position.
- **Notes:** the 30 second interval is the agent's choice (the worker checks at 60 seconds or longer, so a shorter interval would add requests without new data). Nodes are copied from the parsed page with `importNode` and the script never uses `innerHTML`.
- **Cross-workstream edit:** `dashboard.html` belongs to workstream C; the human agreed to this change and it is recorded in issue #53.
- **Source:** issue #53; `docs/styling.md`.

## Demo toggle: explicit state, throttle and feedback (with #53)

- **Date and who:** 2026-12-16, sanay-d-nyu (reported the unresponsive buttons, asked for a throttle, asked that it be part of the #53 pull request and not its own, approved the plan, agreed to editing workstream D files) with Claude Code (claude-sonnet-5-5), which diagnosed and wrote it. Choices not marked as the human's were proposed by the agent.
- **Cause (agent's reading of `demo.py`):** `POST /demo/flaky/toggle` flipped whatever state was stored and the form did not say which button was pressed, and the page gave no feedback while loading. A second click or a click from a stale page (second tab, Back button) gave the opposite state and a message that did not match the button.
- **What:** the route now takes a form field `state` (`up` or `down`), sets exactly that state and flashes a matching message; a missing or other value returns 400 and changes nothing. Each button's form carries the matching hidden value. `GET /demo/flaky` sends `Cache-Control: no-store`. `web-app/app/static/throttle.js`, loaded only on the demo page, is a leading-edge throttle (the human's idea, 3000 ms is the agent's choice) on the form submit: repeats within the wait are ignored. An accepted submit shows "Working…" on a disabled button and a `pageshow` handler resets it when the page is restored from the browser cache.
- **Why more than a throttle (agent's):** a throttle alone only stops double clicks and, by ignoring clicks silently, can make the button feel more dead. It does not fix a stale page.
- **Options considered (agent's):** a debounce, rejected because it delays the first action instead of ignoring repeats; a server-side rate limit, rejected because it needs shared state; keeping the flip and only adding the throttle, rejected for the stale page case.
- **Notes:** the route's input changed (documented in the route table in `docs/implementation-plan.md`); no data model change. `demo.py` and `demo.html` belong to workstream D.
- **Source:** the human's report during review of #53.

## gunicorn threads for the web app

- **Date and who:** 2026-12-16, sanay-d-nyu (found the error while testing the demo toggle in Docker, asked for the fix) with Claude Code (claude-sonnet-5-5), which diagnosed it and proposed `--threads 4`. The human approved the change.
- **What:** `web-app/Dockerfile` now starts gunicorn with `--threads 4`.
- **Cause (agent's reading of the container log):** the single synchronous worker blocked on a connection that never sent a request (gunicorn logged "no URI read" and `WORKER TIMEOUT`), was killed after 30 seconds and restarted. Every other request waited meanwhile. This is a likely cause of the unresponsive demo buttons; it has not been proven.
- **Why threads (agent's):** one process, no new dependency, and one idle connection can no longer block the others. The app keeps its database client in the app config and PyMongo clients are thread-safe; sessions are cookie-based; no module-level mutable state was found.
- **Options considered (agent's):** `--workers 2`, which reduces the problem but each worker can still block; a longer `--timeout`, which only lengthens the stall; an async worker such as gevent, which adds a dependency.
- **Source:** gunicorn log from the human's Docker test.

## Monitor page layout, 1 hour uptime and remembered chart range

- **Date and who:** 2026-12-16, sanay-d-nyu (asked for all three changes and approved the plan) with Claude Code (claude-sonnet-5-5), which designed and wrote them. Choices not marked as the human's were proposed by the agent. `detail.html`, `insights.py` and `chart.js` belong to workstream D; the human agreed to editing them.
- **Layout:** the monitor page has a "Back to dashboard" link and its cards sit in a CSS grid: header, a row of stat tiles, the chart, and recent checks next to incidents. Below 900 px it becomes one column. The styles are in `css/pages.css`, with no new colours.
- **1 hour uptime:** a new tile, calculated from the checks already loaded for the 24 hour figure (no extra query). The window includes a check made exactly one hour ago, like the 24 hour and 7 day windows.
- **Remembered range (agent's choice):** the chosen chart range (1, 24 or 168 hours) is saved in the browser's `localStorage` under `pulsecheck-chart-hours`, the same way the theme is saved. The human asked for it to persist "in a session store or something". A Flask session cookie was considered and not used, because it needs a server request on every click. Consequence: the choice is per browser, shared by all monitors, and is not tied to the account. Anything else stored, or a browser that blocks storage, falls back to 24 hours.
- **Source:** the human's request during testing of #58.

## Demo page on a timer and 5 and 10 second checks (#59)

- **Date and who:** 2026-12-16, sanay-d-nyu (spotted the race on the shared demo state, chose the timer-driven demo, asked for 10 s and then 5 s intervals, approved the plan) with Claude Code (claude-sonnet-5-5), which proposed the options and wrote the code. Choices not marked as the human's were proposed by the agent. The human is to confirm with yeefeizhao (worker), jialiangcao (monitor form) and UIYrj (demo page), whose files change; this entry is updated when they agree.
- **Problem:** the demo state was one shared document that any logged-in user could set, so users toggling at the same time overwrote each other.
- **What:** `GET /demo/flaky` now computes its state from the UTC clock: up for the first 10 seconds of every 20 second cycle, down for the next 10 (the human's choice; the human briefly tried 60 seconds to test and went back to 10). Nothing is stored, so every visitor and the worker see the same state. The page shows "Switches in N seconds" (`demo-countdown.js`) and reloads at zero. The toggle route, the buttons and `throttle.js` are removed; the `no-store` header and gunicorn threads from #58 stay. `demo_state` is no longer used and is left in the database. Agent's note: an incident needs 3 failed checks in a row, so a 10 second outage (at most 2 checks at 5 second intervals) cannot open one; the demo monitor will show warning, not down.
- **Intervals:** the monitor form accepts 5, 10, 60, 300 and 900 seconds (human's choice). The worker wakes every 5 seconds instead of 10 so a 5 second monitor can be due every round. The seeded flaky monitor uses 5 seconds; its fake history stays one check a minute (agent's choice) so the seed does not insert 17,000 rows. The form says to use the short intervals only on your own sites.
- **Options considered:** a 2 second interval, rejected by the human on the agent's advice (one sequential worker, about 300,000 checks a week per monitor, hammering sites); a separate demo page per user (needs a data model change) and a toggle that resets itself, both proposed by the agent and not chosen; keeping the toggle with a shared state, rejected because of the race.
- **Demo address allow-list (human's choice):** the worker refused `http://web-app:5000/demo/flaky` with "Blocked address" when `ALLOW_PRIVATE_TARGETS` was false, so the demo monitor was always down. The human chose to exempt exactly that address in `worker/app/checker.py` (`is_demo_target`), so the demo works locally and on the Droplet with no setting. The match is exact: scheme `http`, host `web-app`, port 5000, path `/demo/flaky`, and no user name, query or fragment; any other address, including other paths and ports on `web-app`, is checked as before, and every redirect target is validated as before. No environment variable or compose change. Risk, explained by the agent and accepted by the human: it is a special case inside the address guard (workstream A's file, to be confirmed with yeefeizhao), and anyone can already request that public route. Options considered (agent's): a public tunnel URL for local use; Droplet-only demo; turning `ALLOW_PRIVATE_TARGETS` on, rejected because it would let any user aim the worker at internal hosts.
- **Editing the interval (human's request):** `update_monitor` now reschedules `next_check_at` to the edit time plus the new interval when the interval changes, so a monitor switched from 15 minutes to 5 seconds does not wait out its old schedule. This edits workstream C's `monitor_store.py` and `monitors.py`.
- **Dashboard refresh now 5 seconds (human's change):** the human asked for the refresh to match the shortest check interval, so `REFRESH_MS` in `dashboard-refresh.js` goes from 30000 to 5000. This supersedes the 30 second choice in the #53 entry above, which was the agent's. Each open dashboard now renders the page (about 3 queries per monitor) every 5 seconds while its tab is visible; hidden tabs still pause.
- **Known limits:** checks run one after another, so about 13 monitors fit in a 5 second round and later ones run late; a 5 second monitor stores about 120,000 checks a week and makes the 24 hour chart heavy. Both are in the README.
- **Source:** issue #59; the human's report during review of #58.
