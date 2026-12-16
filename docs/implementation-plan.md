# PulseCheck: implementation plan

**Project plan shared by the team.** Written Dec 9; the schedule assumes a Dec 16 deadline (confirm the real date).

PulseCheck watches websites. Users add addresses, a background **worker** checks them on a schedule, and the **web app** shows status, response times, uptime and outages.

---

## 1. Design at a glance

```
browser → web-app (Flask) → mongodb ← worker (Python loop) → monitored websites
```

- The two custom services talk **only through MongoDB**. The web app writes monitors; the worker writes checks and incidents.
- That makes the data model (section 3) the contract between them. Agree on it first and neither side blocks the other.
- Both services are built, tested and deployed by their own workflow, as in the scaffold.

### Decisions already made (keeps scope small)

| Topic | Decision |
|---|---|
| Accounts | Username and password; hashes via `werkzeug.security`; Flask session cookie |
| Check method | `GET`, body never downloaded; 10 second timeout; up to 3 redirects |
| Success | Final status code equals the monitor's expected status (default 200) |
| Incident | Opens after 3 failed checks in a row; closes at the next success |
| Intervals | 60 s, 5 min or 15 min |
| Limits | 5 monitors per user; old checks deleted after 7 days |
| Worker | One process, checks run one after another, wakes every 5 seconds |
| Charts | Chart.js loaded from a CDN |
| Security | Worker refuses private and internal addresses (section 4, step 3) |

### Status shown for a monitor

| Status | Meaning |
|---|---|
| `paused` | Monitor is paused |
| `pending` | No check yet |
| `up` | Last check succeeded |
| `warning` | Last check failed but no incident is open yet |
| `down` | An incident is open |

**Uptime %** = successful checks ÷ all checks in the window (1 h, 24 h and 7 days), one decimal, or "–" with no checks.

---

## 2. Project layout (end state)

```
├── web-app/
│   ├── app/
│   │   ├── main.py        create_app, blueprints, indexes
│   │   ├── auth.py        register, login, logout, login_required
│   │   ├── account.py     settings: change username, change password
│   │   ├── monitors.py    dashboard, detail, create, edit, delete, pause
│   │   ├── stats.py       status, uptime, average response (pure functions)
│   │   ├── demo.py        /demo/flaky test endpoint
│   │   ├── seed.py        starter data
│   │   ├── templates/     base, login, register, dashboard, detail, form
│   │   └── static/        style.css, chart.js (page script)
│   └── tests/
├── worker/                (renamed from api/)
│   ├── app/
│   │   ├── main.py        loop, signal handling, index setup
│   │   ├── checker.py     address validation and the HTTP check
│   │   ├── incidents.py   open and close incidents
│   │   └── runner.py      run_once: find due monitors and process them
│   └── tests/
├── docker-compose.yml
├── env.example
└── .github/workflows/     web-app.yml  worker.yml  lint.yml  (+ course files)
```

---

## 3. Data model (the contract)

All times are UTC. Mongo hands back naive datetimes in UTC; add `tzinfo=timezone.utc` only when sending times to the browser.

| Collection | Fields | Written by |
|---|---|---|
| `users` | `username` (unique), `password_hash`, `created_at` | web-app |
| `monitors` | `owner_id`, `name`, `url`, `interval_seconds`, `expected_status`, `paused`, `next_check_at`, `consecutive_failures`, `created_at` | web-app creates and edits; worker updates `next_check_at` and `consecutive_failures` |
| `checks` | `monitor_id`, `ok`, `status_code` (or null), `response_ms` (or null), `error` (or null), `checked_at` | worker |
| `incidents` | `monitor_id`, `started_at`, `ended_at` (null while open), `last_error` | worker |
| `demo_state` | `name`, `up` (bool) | unused since the demo page follows the clock; left in place |

**Indexes:** `users.username` unique; `monitors(next_check_at)`; `checks(monitor_id, checked_at)`; `checks.checked_at` with a 7-day TTL; `incidents(monitor_id, started_at)`.

## Configuration

| Variable | Used by | Purpose |
|---|---|---|
| `MONGO_URI`, `MONGO_INITDB_ROOT_USERNAME`, `MONGO_INITDB_ROOT_PASSWORD` | all | Database (already in the scaffold) |
| `WEB_APP_PORT`, `DOCKERHUB_USERNAME` | compose | Already in the scaffold |
| `SECRET_KEY` | web-app | Signs session cookies. Long random string. **New** |
| `ALLOW_PRIVATE_TARGETS` | worker | `true` only on a dev machine, so the worker may check local addresses. Default `false`. The exact address `http://web-app:5000/demo/flaky` is allowed either way. **New** |

## Web app routes

| Route | Purpose |
|---|---|
| `GET /` | Redirect to dashboard or login |
| `GET/POST /register`, `GET/POST /login`, `POST /logout` | Accounts |
| `GET /settings`, `POST /settings/username`, `POST /settings/password` | Change username or password (needs the current password) |
| `GET /dashboard` | The user's monitors with status, 24 h uptime, average response |
| `GET/POST /monitors/new` | Add a monitor |
| `GET /monitors/<id>` | Detail: chart, recent checks, incidents |
| `GET/POST /monitors/<id>/edit` | Edit |
| `POST /monitors/<id>/pause`, `POST /monitors/<id>/delete` | Pause or resume, delete |
| `GET /api/monitors/<id>/checks?hours=24` | JSON for the chart |
| `GET /demo/flaky` | A target that is up (200) for 10 seconds, then down (503) for 10 seconds, from the UTC clock |

Every `/monitors/<id>` route returns 404 if the monitor is not the logged-in user's.

---

## 4. Steps

Each step ends with something working and ends in a pull request. Keep PRs small and merge often. "Test" lists what to cover for the 80% requirement.

### Step 0: Get the scaffold live
Prove the pipeline before building features.
- Merge the scaffold branch into `main`.
- Create the Docker Hub token and Droplet; add the secrets (README "Deployment").
- Confirm that a push to `main` builds, pushes images and deploys, and that the page loads at the Droplet's address.
- **Done when:** both workflows are green and the live page can save a message.

### Step 1: Rename `api` to `worker`
Mechanical, and it unblocks everything else.
- `git mv api worker`.
- Rename `.github/workflows/api.yml` to `worker.yml` and replace `api` throughout (name, `working-directory`, image `final-project-worker`, the deploy command).
- Update the `lint.yml` matrix, `docker-compose.yml` and the README table.
- Drop `gunicorn` from `worker/requirements.txt`.
- **Done when:** workflows and `docker compose up --build` still pass with the placeholder code.

### Step 2: Configuration and compose
- `docker-compose.yml`: the worker has no `ports` and no `API_URL`; `web-app` depends only on `mongodb`; add `SECRET_KEY` to `web-app` and `ALLOW_PRIVATE_TARGETS` to `worker`.
- `env.example`: add both new variables with dummy values (`SECRET_KEY=change-me`, `ALLOW_PRIVATE_TARGETS=true` for local use).
- Worker `Dockerfile`: remove `EXPOSE`, set `ENV PYTHONUNBUFFERED=1`, `CMD ["python", "-m", "app.main"]`.
- Add `SECRET_KEY` to the Droplet's `.env`, with `ALLOW_PRIVATE_TARGETS=false`.
- **Done when:** `docker compose config` is valid and both containers start.

### Step 3: Worker, checker (`checker.py`)
Everything about checking one address.
- `is_public_host(host)`: resolve with `socket.getaddrinfo`; every address must be `ipaddress.ip_address(...).is_global`. This blocks private, loopback and link-local addresses (including the cloud metadata address). Bypassed when `ALLOW_PRIVATE_TARGETS=true`.
- `check_url(url, expected_status, timeout=10)`: follow redirects by hand (max 3), validating each hop, using `requests.get(..., stream=True, allow_redirects=False)` and closing the response without reading the body. Send a `User-Agent: PulseCheck/1.0`.
- Return `{ok, status_code, response_ms, error}`. Timeouts, DNS failures, SSL errors, blocked addresses and too many redirects all give `ok=False` with a short `error`; this function never raises.
- **Test:** monkeypatch `getaddrinfo` and `requests.get`. Cover success, wrong status, timeout, DNS failure, private address blocked, redirect to a private address blocked, redirect loop, bypass flag.

### Step 4: Worker, incidents (`incidents.py`)
- `record_result(database, monitor, result, now)`:
  - Insert the `checks` document.
  - On failure: add 1 to `consecutive_failures`; at 3 with no open incident, insert an incident (`ended_at` null, `last_error` from the result). While open, keep `last_error` current.
  - On success: reset `consecutive_failures` to 0 and close any open incident (`ended_at = now`).
- Take `now` as an argument so tests do not depend on the clock.
- **Test:** 1 and 2 failures open nothing; the 3rd opens one; a 4th failure opens no second; a success closes it; success resets the count.

### Step 5: Worker, runner and loop (`runner.py`, `main.py`)
- `run_once(database, now, check=check_url)`: find monitors where `paused` is false and `next_check_at <= now`; for each, run `check`, call `record_result`, set `next_check_at = now + interval_seconds`. One bad monitor must not stop the rest (catch and log per monitor).
- `ensure_indexes(database)`: creates the indexes in section 3, including the 7-day TTL.
- `main()`: read `MONGO_URI`, ensure indexes, then loop `run_once` then sleep 10 s. Handle `SIGTERM` and `SIGINT` so `docker stop` exits cleanly. Log one line per check.
- **Test:** only due, unpaused monitors are checked; `next_check_at` advances; one failing monitor does not block another; indexes exist.
- **Done when:** with a monitor inserted by hand, `docker compose logs worker` shows checks and `checks` fills up.

### Step 6: Web app, structure
- Split `main.py` into `create_app` plus blueprints in `auth.py` and `monitors.py`; read `SECRET_KEY` from the environment; create the unique `users.username` index.
- Add `templates/base.html` (nav, flash messages, logged-in username) that all other pages extend.
- Add a tiny helper for "current user" and a `login_required` decorator that redirects to `/login`.
- **Test:** the app builds with `mongomock`; an unauthenticated request to a protected route redirects to login.

### Step 7: Web app, accounts (`auth.py`)
- Register: username 3–30 letters/digits/underscore, password at least 8 characters, reject duplicates, store the hash, log the user in.
- Login: verify the hash, store `user_id` in the session. Use one generic error message for both unknown user and wrong password.
- Logout: `POST` only; clear the session.
- **Test:** register, duplicate username, short password, login success and failure, logout, protected redirect.

### Step 8: Web app, monitor CRUD (`monitors.py`)
- Form fields: name (1–50 characters), URL, interval (5, 10, 60, 300 or 900 seconds), expected status (100–599).
- Validate that the URL starts with `http://` or `https://` and has a host. Do **not** try to block private addresses here; the worker does that.
- Create: refuse a sixth monitor; set `next_check_at = now` so the worker picks it up quickly, `consecutive_failures = 0`, `paused = false`.
- Edit, pause/resume and delete. Delete also removes that monitor's `checks` and `incidents`.
- Ownership check on every route (404 otherwise).
- **Test:** each validation rule, limit of 5, another user's monitor returns 404, delete cascades.

### Step 9: Web app, stats and dashboard (`stats.py`)
- Pure functions, easy to test: `monitor_status(monitor, latest_check, open_incident)`, `uptime_percent(checks)`, `average_response(checks)`.
- Dashboard: for each monitor, fetch the latest check, any open incident and the last 24 h of checks; show a coloured status badge, uptime, average response and last-checked time, with a link to the detail page.
- Empty state: a short message and an "Add monitor" button.
- **Test:** every status, uptime with zero/some/all failed checks, average ignoring failed checks, dashboard renders with and without monitors.

### Step 10: Web app, detail page and chart
- `/api/monitors/<id>/checks?hours=24`: limit the allowed values to 1, 24 or 168 and return `{checks: [{t, ok, ms}]}` oldest first, with ISO times.
- Detail page: header (name, URL, status), numbers (24 h uptime, 7 d uptime, average response), the chart (response time line, failed checks marked), the last 20 checks and the list of incidents with their durations.
- `static/chart.js` fetches the JSON and draws it with Chart.js; hour-range buttons reload the chart.
- **Test:** JSON shape, bad `hours` value, other user's monitor returns 404, detail page lists incidents.

### Step 11: Demo target and starter data
- `demo.py`: `GET /demo/flaky` returns 200 for the first 10 seconds of each 20 second cycle (UTC clock) and 503 for the rest. There is no toggle.
- Why: it shows an outage and recovery on its own, and there is no shared state to race on. On the Droplet, monitor `http://<droplet-ip>/demo/flaky`.
- `seed.py`: creates a demo user and a few monitors (a couple of public sites plus the flaky page). Run with `docker compose exec web-app python -m app.seed`. Safe to run twice.
- **Test:** both demo states, toggle requires login, seed creates the data once.

### Step 12: Polish
- `style.css`: simple, consistent layout; green, amber, red and grey badges; mobile-friendly table.
- Friendly 404 and 500 pages; form errors shown next to the field; confirm before delete.
- Escape all user-provided text (Jinja does this by default; do not use `|safe`).
- **Done when:** the whole flow can be used without reading any raw error.

### Step 13: Quality gate
- In each service: `pytest` (coverage at least 80%), `pylint --recursive=y .`, `black --check .`.
- Check docstrings: one short comment per function, nothing extra.
- Fix gaps, and confirm all workflows are green on a pull request.

### Step 14: Deploy and end-to-end check
Walk through it on the Droplet as a real user:
1. Register and log in.
2. Add the flaky demo page with a 60 s interval and a public site.
3. Wait for checks; see status turn `up` and the chart fill.
4. Toggle the demo down; after 3 failed checks, the status becomes `down` and an incident appears.
5. Toggle it up; the incident closes.
6. Redeploy (push a trivial change) and confirm data survives and the worker resumes.
7. Try to add `http://localhost` or the Droplet's internal address and confirm the check fails with a "blocked" error.

### Step 15: Documentation and submission
- README: plain-language description, CI/CD badge for each service, Docker Hub links, teammate names as GitHub links, run and test instructions, environment variables, how to load starter data (step 11).
- Send the course admins the real `.env` contents and instructions by the due date.
- Clone fresh into an empty folder and follow the README exactly; fix whatever does not work.
- Post the repository link where the instructor asked.

### Step 16: Stretch (only if time remains)
In rough priority: alert on incident open/close by Discord webhook; keyword check (page must contain some text); public status page; pause all; run checks in parallel with a thread pool; CSRF tokens.

---

## 5. Schedule

| Dates | Steps | Result |
|---|---|---|
| Dec 9–10 | 0, 1, 2 | Pipeline live; services renamed and configured |
| Dec 10–12 | 3–5 (worker) and 6–8 (web app) | These two tracks are independent once the data model is agreed |
| Dec 12–13 | 9, 10 | Dashboard and charts |
| Dec 13–14 | 11, 12 | Demo page, starter data, polish |
| Dec 14–15 | 13, 14 | All green; verified on the Droplet |
| Dec 15–16 | 15, buffer | README, hand-off, fresh-clone test |

## 6. Working rules
- One feature branch and one pull request per step, or smaller. Merge with a merge commit rather than squash so commit counts are kept.
- One-line commit messages (the repo's hook enforces this).
- Run black, pylint and pytest locally before pushing.
- Never change the course automation files.
- Change the data model only by agreeing with everyone first, since both services depend on it.

## 7. Known limits (be upfront in the README)
- Plain HTTP on the Droplet: passwords cross the network unencrypted, so use throwaway passwords. HTTPS needs a domain.
- Checks run one after another, so the 5-monitor limit keeps the worker on schedule.
- The address check resolves the name just before connecting, so a hostile DNS server could in theory still trick it. This is acceptable for a course project.

## 8. Definition of done

- [ ] At least 3 subsystems: web-app, worker, MongoDB
- [ ] Each custom service in its own directory with its own `Dockerfile`
- [ ] Images published to Docker Hub
- [ ] One workflow per service: runs on push and pull request to `main`, builds, tests, delivers and deploys
- [ ] At least 80% test coverage in each service
- [ ] README with badges, Docker Hub links, teammate links, run instructions, environment variables and starter data
- [ ] `env.example` in the repo; real `.env` given to the admins
- [ ] Verified from a fresh clone
