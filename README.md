# PulseCheck

[![web-app](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/web-app.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/web-app.yml)
[![worker](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/worker.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/worker.yml)
[![lint](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/lint.yml/badge.svg)](https://github.com/software-students-fall2026/final-project-goodTeam/actions/workflows/lint.yml)

PulseCheck is a website uptime monitor. You add the addresses of up to 5 websites, and a background worker checks each one on a schedule. The dashboard shows whether each site is up, slow or down, how often it was up over the last day, and how fast it answered. When a site fails three checks in a row, PulseCheck records an incident and closes it when the site comes back.

[Visit Demo](http://162.243.204.197/login)

Built for the NYU software engineering final project. The decisions and how AI agents were used are in [`ai/decisions.md`](ai/decisions.md) and the team report, `ai/report.md`.

## Team

| Person | Workstream |
|---|---|
| [sanay-d-nyu](https://github.com/sanay-d-nyu) | B: accounts, settings, styling, starter data, docs |
| [yeefeizhao](https://github.com/yeefeizhao) | A: the worker |
| [jialiangcao](https://github.com/jialiangcao) | C: monitors |
| [UIYrj](https://github.com/UIYrj) | D: insights |

## How it works

```
browser  ->  web-app (Flask)  ->  MongoDB  <-  worker (Python)  ->  the monitored websites
```

The web app and the worker never talk to each other. They share one MongoDB database, which holds users, monitors, checks and incidents. The full design is in [`docs/implementation-plan.md`](docs/implementation-plan.md).

| Subsystem | Directory | Image or port |
|---|---|---|
| Web app (Flask) | `web-app/` | [`sanaydaptardar/final-project-web-app`](https://hub.docker.com/r/sanaydaptardar/final-project-web-app), port 5001 on the host |
| Worker (Python) | `worker/` | [`sanaydaptardar/final-project-worker`](https://hub.docker.com/r/sanaydaptardar/final-project-worker), internal only |
| MongoDB | official `mongo:7` image | internal only |

- **Worker:** every 5 seconds it looks for monitors that are due and not paused, requests each address (10 second timeout, up to 3 redirects, private addresses refused unless `ALLOW_PRIVATE_TARGETS=true`), and stores the result. A site is down only after 3 failures in a row, which opens an incident; the next success closes it. Old checks are deleted after 7 days.
- **Accounts and settings:** register, log in and log out; the settings page changes the username or password, and a password change signs out other devices. Light and dark themes follow the system setting.
- **Monitors:** add a monitor with a name, address, check interval (5 seconds, 10 seconds, 1, 5 or 15 minutes) and the status code you expect (200 by default). You can edit, pause, resume and delete it. The dashboard lists your monitors with a status badge, 24 hour uptime, average response time and when it was last checked.
- **Insights:** each monitor's page has a back link to the dashboard and shows uptime for the last hour, day and week, and a response-time chart (last hour, day or week, failed checks marked in red; the range you pick is remembered in your browser), the recent checks and the incident history. `/demo/flaky` is a test page that switches by itself between working (200) and failing (503) every 10 seconds, so an outage and recovery show up on their own.

## Run

Requires Docker with Compose, on macOS, Linux or Windows.

```bash
cp env.example .env
docker compose up --build -d
```

Port 5001 must be free; to use another port, set `WEB_APP_PORT` in `.env` before starting. Open <http://localhost:5001>. Register an account, or load the starter data below and log in as the demo user.

```bash
docker compose down      # stop, keep data
docker compose down -v   # stop, delete data
```

### Environment variables

| Variable | Purpose |
|---|---|
| `MONGO_URI` | Full connection string (DSN) for the web app and the worker |
| `MONGO_INITDB_ROOT_USERNAME`, `MONGO_INITDB_ROOT_PASSWORD` | Account Mongo creates on first start; must match `MONGO_URI` |
| `WEB_APP_PORT` | Host port for the web app |
| `SECRET_KEY` | Signs the web app's session cookies; use a long random string on the server |
| `ALLOW_PRIVATE_TARGETS` | `true` lets the worker check any local address (development only); keep `false` on the server. The demo page address is always allowed |
| `DOCKERHUB_USERNAME` | Docker Hub account that holds the images |

Use only letters and digits in the password, or percent-encode it in `MONGO_URI`. If you change the credentials after the first run, use `down -v` (this deletes the data): Mongo only applies them to an empty volume.

The real `.env` is not in the repository. `env.example` holds dummy values that work locally as they are. For the server, copy it to `~/app/.env` on the Droplet and change `MONGO_URI` and `MONGO_INITDB_ROOT_PASSWORD` (the same strong password in both), `SECRET_KEY` (for example `python3 -c "import secrets; print(secrets.token_hex(32))"`), `WEB_APP_PORT=80` and `ALLOW_PRIVATE_TARGETS=false`. The real file is sent to the course admins by the due date; it is never committed.

## Starter data

With the stack running, create a demo account with four monitors and a day of fake history:

```bash
docker compose exec web-app python -m app.seed --with-history
```

Log in as `demo` with password `demo-password-1`. Options: `--password PW` sets another password, `--flaky-url URL` changes the address of the flaky demo monitor (on the server use `http://<droplet-ip>/demo/flaky`), and leaving out `--with-history` skips the fake checks. Run it before the worker's first checks, so the history is not skipped. Running it twice is safe: it never changes an existing password or edited monitor. The flaky monitor checks every 5 seconds. The worker always allows exactly `http://web-app:5000/demo/flaky` (the demo page inside the Compose network), even with `ALLOW_PRIVATE_TARGETS=false`, so no setting is needed for it. A database seeded earlier keeps its old 60 second flaky monitor; edit it to 5 seconds.

## Test and lint

Requires Python 3.12. Run from `worker/` or `web-app/`:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/pylint --recursive=y .
.venv/bin/black --check .
```

On Windows, use `py -3.12 -m venv .venv` and `.venv\Scripts\<tool>`. Coverage must stay at or above 80% per service.

## Deployment

Every push and pull request to `main` tests and builds each service. A push to `main` (including a merge) also pushes the image to Docker Hub and deploys it.

One-time setup:

1. Create a Docker Hub access token.
2. Create a Digital Ocean Droplet with Docker and Compose installed.
3. Add a deploy-only SSH key (no passphrase) to the Droplet.
4. On the Droplet, create `~/app/.env` from `env.example` with a strong password (in both `MONGO_URI` and `MONGO_INITDB_ROOT_PASSWORD`), `WEB_APP_PORT=80` and your `DOCKERHUB_USERNAME`.
5. Add these repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Value |
|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub account name |
| `DOCKERHUB_TOKEN` | Docker Hub access token |
| `DO_HOST` | Droplet IP address |
| `DO_USER` | SSH user on the Droplet |
| `DO_SSH_KEY` | Private deploy key |
| `DO_KNOWN_HOSTS` | Output of `ssh-keyscan <droplet IP>` |

Images are published at the two Docker Hub links above.

## Known limits

- The Droplet serves plain HTTP, so passwords cross the network unencrypted; use throwaway passwords. HTTPS needs a domain.
- Checks run one after another, so the limit of 5 monitors per user keeps the worker on schedule. At about 0.4 seconds a check, roughly 13 monitors fit in a 5 second round; beyond that checks run late. The 5 and 10 second intervals store a lot of checks (a 5 second monitor makes about 120,000 a week) and make the 24 hour chart heavy, so use them only on your own sites.
- The worker resolves a name just before connecting, so a hostile DNS server could in theory still trick the private-address check. This and the proxy case are accepted for a course project and logged in `ai/decisions.md`.

## More

- [`docs/implementation-plan.md`](docs/implementation-plan.md): design, data model and routes
- [`docs/work-division.md`](docs/work-division.md): who built what
- [`docs/styling.md`](docs/styling.md): the styling guide
- [`ai/decisions.md`](ai/decisions.md): the decision log
