# PulseCheck: dividing the work among four people

**Project plan shared by the team.** Companion to `implementation-plan.md`, which has the full design (data model, routes, rules). This document only says who builds what.

## 1. How the split works

- **Four workstreams, one per person:** Worker, Foundation, Monitors, Insights. Decide who takes which.
- **Each workstream owns its own files.** Nobody edits another person's files, so merge conflicts are rare.
- **Everyone can test alone.** Tests use `mongomock` and fake data, so nobody needs another person's code to be finished.
- **Each workstream is sized at roughly 6 pull requests and 500–700 lines** (code, tests, templates, docs), so contribution counts stay similar. These are estimates, not targets to pad.

| Workstream | Owns | Rough size |
|---|---|---|
| **A. Worker** | everything in `worker/`, compose and env config | ~600 lines |
| **B. Foundation** | web app shell, accounts, styling, starter data, deployment, README | ~600 lines |
| **C. Monitors** | adding, editing, pausing, deleting monitors; the dashboard | ~600 lines |
| **D. Insights** | stats, detail page, chart, demo page | ~600 lines |

---

## 2. Kickoff (all four, under an hour, Dec 9)

Agree on this contract once. After that, everyone works alone.

**Data model:** exactly as in `implementation-plan.md`, section 3. Do not change it without telling everyone.

**Shared code in `web-app/app/common.py`** (written by B in the first PR):

| Name | Behaviour |
|---|---|
| `get_database()` | Returns `current_app.config["DATABASE"]` |
| `current_user()` | The logged-in user's document, or `None` |
| `login_required` | Decorator: redirects to `/login` when logged out |
| `owned_monitor_or_404(monitor_id)` | The monitor if the current user owns it, else 404 (also 404 for a malformed id) |
| `utcnow()` | Current UTC time (tests replace it) |

**Session:** `session["user_id"]` holds the user's id as a string.

**Test helpers in `web-app/tests/conftest.py`** (B): fixtures `database`, `app`, `client`, plus `login(client, database)` that creates a user, logs them in and returns the user's id. C and D use it instead of the real login page.

**Blueprints** (all created empty in B's first PR, so `main.py` is never edited again):

| File | Owner | Routes |
|---|---|---|
| `auth.py` | B | `/`, `/register`, `/login`, `/logout` |
| `account.py` | B | `/settings`, `/settings/username`, `/settings/password` |
| `monitors.py` | C | `/dashboard`, `/monitors/new`, `/monitors/<id>/edit`, `/monitors/<id>/pause`, `/monitors/<id>/delete` |
| `insights.py` | D | `/monitors/<id>`, `/api/monitors/<id>/checks` |
| `demo.py` | D | `/demo/flaky`, `/demo/flaky/toggle` |

**Templates:** every page extends `base.html`, which provides the blocks `title`, `content` and `scripts`. Each person creates only their own template files.

**Style class names** (B implements them; C and D just use them):
`.card`, `.table`, `.btn`, `.btn-danger`, `.form-field`, `.error`, `.muted`, and status badges `.badge.up`, `.badge.warning`, `.badge.down`, `.badge.paused`, `.badge.pending`.

**Stats functions in `web-app/app/stats.py`** (D writes, C uses):

| Function | Returns |
|---|---|
| `monitor_status(monitor, latest_check, open_incident)` | `"paused"`, `"pending"`, `"up"`, `"warning"` or `"down"` |
| `uptime_percent(checks)` | Percentage rounded to 1 decimal, or `None` with no checks |
| `average_response(checks)` | Milliseconds (integer) ignoring failed checks, or `None` |
| `format_duration(start, end)` | Text such as `"4m 12s"`; `end` may be `None` (still open) |

**First PRs, merged on Dec 9–10 so others can build on them:** A's rename (A1) and B's skeleton (B1). Until the skeleton is merged, C and D start with pieces that need nothing from it (listed below).

---

## 3. Workstream A: Worker

Everything in `worker/`, plus the compose and environment changes. Fully independent of the web app: it only needs the data model.

| # | Pull request | Contents |
|---|---|---|
| A1 | Rename and configure *(Dec 9)* | `git mv api worker`; rename `api.yml` to `worker.yml`; update `lint.yml`, `docker-compose.yml`, README table; remove the `api` port and `API_URL`; add `SECRET_KEY` (web-app) and `ALLOW_PRIVATE_TARGETS` (worker) to compose and `env.example`; worker `Dockerfile` without `EXPOSE`, with `PYTHONUNBUFFERED=1` and `CMD ["python", "-m", "app.main"]`; drop `gunicorn` |
| A2 | Address validation | `checker.is_public_host`; bypass with `ALLOW_PRIVATE_TARGETS`; tests |
| A3 | The HTTP check | `checker.check_url`: manual redirects (max 3, each validated), 10 s timeout, never raises, returns `{ok, status_code, response_ms, error}`; tests for every failure type |
| A4 | Incidents | `incidents.record_result`: insert check, failure count, open after 3, keep `last_error` current, close on success; tests |
| A5 | Runner and indexes | `runner.run_once` (due, unpaused monitors; advance `next_check_at`; one bad monitor must not stop the rest) and `ensure_indexes` (including the 7-day TTL); tests |
| A6 | Main loop | `main.py`: connect, ensure indexes, loop every 10 s, handle `SIGTERM` and `SIGINT`, one log line per check; run it under compose against a hand-inserted monitor and confirm checks appear |

**Tests:** at least 80% coverage in `worker/`; pass `now` into functions instead of reading the clock.
**Does not need:** anything from B, C or D.
**Hand-off:** once the worker is running, tell D so they can see real check data in the chart.

---

## 4. Workstream B: Foundation

The web app's shell and accounts, styling, starter data, and everything about getting it deployed and documented.

| # | Pull request | Contents |
|---|---|---|
| B1 | Skeleton *(Dec 9)* | `create_app(database)` storing `DATABASE` in config and reading `SECRET_KEY`; `common.py` (section 2); empty blueprints registered; `conftest.py` fixtures and `login` helper; minimal `base.html` with the three blocks, nav (Dashboard, Demo, Log out) and flash messages; unique `users.username` index; tests |
| B2 | Accounts | `auth.py`: register (username 3–30 letters/digits/underscore, password at least 8 characters, no duplicates), login (one generic error message), logout (`POST`), `/` redirect; `register.html`, `login.html`; tests |
| B3 | Styling | `style.css` implementing every class listed in section 2; responsive layout; confirm-before-delete script (`data-confirm` attribute on forms) |
| B4 | Error pages | `404.html`, `500.html`, consistent form-error display; tests |
| B5 | Starter data | `seed.py`: demo user and a few monitors (public sites plus the flaky page); option `--with-history` that inserts fake checks and incidents so C and D can see real-looking pages before the worker exists; safe to run twice; tests |
| B6 | README and docs | Plain-language description; CI badge for each service; Docker Hub links; teammate links; run, test and environment instructions; how to load starter data; short "how it works" paragraphs sent by A, C and D |

**Non-code tasks (B owns):**
- **Dec 9–10:** the repo owner creates the Docker Hub token and the Droplet and adds the secrets, then gets the scaffold merged to `main` with both workflows green (step 0 in the implementation plan).
- **Dec 14–15:** run the full end-to-end walkthrough from `implementation-plan.md` step 14, send the real `.env` to the course admins, do the fresh-clone test and post the repository link.

**Tests:** at least 80% coverage on their files (checked together for the whole `web-app/` run).
**Needs from others:** nothing to start. Only the README needs short notes from A, C and D.

---

## 5. Workstream C: Monitors

Everything about creating and managing monitors, and the dashboard that lists them. All in `monitors.py` and its templates.

| # | Pull request | Contents |
|---|---|---|
| C1 | Form validation *(needs nothing; start here)* | Pure function `validate_monitor_form(form)`: name 1–50 characters, URL starts with `http://` or `https://` and has a host, interval in 60/300/900, expected status 100–599; returns cleaned values and errors; tests for every rule |
| C2 | Create | `GET/POST /monitors/new`; limit 5 per user; sets `next_check_at = now`, `consecutive_failures = 0`, `paused = false`; `monitor_form.html` (shared by create and edit); tests |
| C3 | Edit and pause | `GET/POST /monitors/<id>/edit`; `POST /monitors/<id>/pause` toggles; uses `owned_monitor_or_404`; tests including another user's monitor |
| C4 | Delete | `POST /monitors/<id>/delete`, which also deletes that monitor's `checks` and `incidents`; tests for the cascade and for ownership |
| C5 | Dashboard | `GET /dashboard`: for each monitor, the latest check, open incident and last 24 h of checks; shows badge, 24 h uptime, average response and last-checked time using D's stats functions; empty state with an "Add monitor" button; `dashboard.html` |
| C6 | Dashboard tests and polish | Tests for each status shown, empty state, only own monitors listed; fix anything found when using the seeded history |

**Needs from others:**
- **B's skeleton** for C2 onward. Until it merges, do C1.
- **D's `stats.py`** for C5. D delivers it first (about Dec 10), well before C5. If it is late, write against the signatures in section 2 and use a temporary local stub.
- **B's seed** (`--with-history`) helps with C5 but is not required.

---

## 6. Workstream D: Insights

The read-only views of check data: stats, the detail page, the chart, and the demo page.

| # | Pull request | Contents |
|---|---|---|
| D1 | Stats *(needs nothing; do first, by Dec 10)* | `stats.py` with the four functions in section 2; tests for every status, zero/some/all failed checks, averages ignoring failures, durations including an open incident |
| D2 | Chart data endpoint | `GET /api/monitors/<id>/checks?hours=1\|24\|168` returning `{checks: [{t, ok, ms}]}` oldest first with ISO times and `Z`; 400 for other values; 404 for another user's monitor; tests |
| D3 | Detail page | `GET /monitors/<id>`: header with name, URL and status badge; 24 h uptime, 7 d uptime and average response; last 20 checks; incident list with durations; `detail.html`; tests |
| D4 | Chart | `static/chart.js` plus Chart.js from the CDN: response-time line, failed checks marked, buttons for 1 h / 24 h / 7 d |
| D5 | Demo target | `demo.py`: `GET /demo/flaky` returns 200 when `demo_state.up` is true and 503 otherwise, and shows a page with the current state and a toggle button (login required for `POST /demo/flaky/toggle`); `demo.html`; tests for both states and the login requirement |
| D6 | Detail polish | Empty states ("no checks yet"), time formatting, anything found while using the seeded history; tests |

**Needs from others:**
- **B's skeleton** for D2 onward (D1 needs nothing).
- **B's seed** (`--with-history`) to see the chart without the worker; until then, insert fake checks in tests.
- **A's worker** only for the final real-data check.

---

## 7. Dependencies at a glance

| Who waits | For what | When it is ready | Meanwhile |
|---|---|---|---|
| C, D | B1 skeleton | Dec 9–10 | C1 and D1 need nothing from it |
| C5 | D1 stats | about Dec 10 | Use the signatures with a stub |
| C, D | B5 seed with history | about Dec 11–12 | Insert fake data in tests |
| D | A6 running worker | about Dec 12–13 | Use seeded history |
| B6 | Notes from A, C, D | Dec 13–14 | B writes the rest first |

There are no circular waits: A depends on nobody, B1 on nobody, D1 on nobody, and C5 only on D1.

## 8. Rules for everyone

- Edit only your own files. If you need a change in someone else's file, ask them; for the shared `common.py` contract, tell all four.
- One short comment (docstring) per function; run `black`, `pylint` and `pytest` before each push.
- One feature branch per pull request, one-line commit messages, merge with a merge commit (no squash).
- Open pull requests early and small; review each other's within a day.

## 9. Schedule

| Dates | A. Worker | B. Foundation | C. Monitors | D. Insights |
|---|---|---|---|---|
| **Dec 9** | Kickoff; A1 | Kickoff; B1; start infra | Kickoff; C1 | Kickoff; D1 |
| **Dec 10–11** | A2, A3 | Infra done, B2, B3 | C2, C3 | D1 merged, D2, D3 |
| **Dec 12–13** | A4, A5 | B4, B5 | C4, C5 | D4, D5 |
| **Dec 13–14** | A6, worker verified | B6 draft | C6 | D6 |
| **Dec 14–15** | Fix issues | End-to-end test on the Droplet, admin hand-off, fresh clone | Fix issues | Fix issues |
| **Dec 16** | Buffer | Buffer | Buffer | Buffer |

## 10. Integration (all four, Dec 14)

1. Everything merged to `main`; all workflows green.
2. Run `implementation-plan.md` step 14 together on the Droplet.
3. Each person confirms their own part works live and fixes any bugs in it.
4. B does the fresh-clone test and submits.
