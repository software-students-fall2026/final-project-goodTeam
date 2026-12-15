# Final Project

An exercise to put to practice software development teamwork, subsystem communication, containers, deployment, and CI/CD pipelines. See [instructions](./instructions.md) for details.


| Subsystem | Directory | Port |
|---|---|---|
| Web app (Flask) | `web-app/` | 5001 on the host |
| Worker (Python) | `worker/` | internal only |
| MongoDB | official `mongo:7` image | internal only |

## Run

Requires Docker with Compose.

```bash
cp env.example .env
docker compose up --build -d
```

Open <http://localhost:5001>. No starter data is needed.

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
| `ALLOW_PRIVATE_TARGETS` | `true` lets the worker check local addresses (development only); keep `false` on the server |
| `DOCKERHUB_USERNAME` | Docker Hub account that holds the images |

Use only letters and digits in the password, or percent-encode it in `MONGO_URI`. If you change the credentials after the first run, use `down -v` (this deletes the data): Mongo only applies them to an empty volume.

## Test and lint

Requires Python 3.12. Run from `worker/` or `web-app/`:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/pylint --recursive=y .
.venv/bin/black --check .
```

On Windows, use `py -3.12 -m venv .venv` and `.venv\Scripts\<tool>`.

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
