# spawnd

> Durable orchestration for teams of coding agents.

Give spawnd a plan, and it runs Claude, Codex and OpenAI agents against your repository on isolated git worktrees, with every claim, event, check, cost and commit recorded in Postgres. Workers can crash, restart or scale out, and nothing is lost: the database is the source of truth, Redis only wakes workers up, and object storage keeps redacted output.

```bash
spawnd run -p "Improve the parser error message" --check "pytest tests/test_parser.py"
spawnd worker --poll
spawnd status <run-id>
```

## Why spawnd

Running one agent in a terminal is easy. Running many of them unattended, on real repositories, is where things break: a worker dies mid-task, two agents edit the same tree, a secret ends up in a log, nobody can say which commit came from which prompt.

spawnd treats agent work like any other production job queue:

- **Durable by default.** Runs, agents, attempts, leases, events and provenance live in Postgres. Redis can be wiped and rebuilt from it with `spawnd reconcile`.
- **Isolated execution.** Each agent works in its own git worktree. Write-capable runtimes refuse to start unless the worker declares an isolation boundary (container, jail or VM).
- **Verified results.** Attach a check command to any agent. The check result is stored next to the patch, logs and git provenance.
- **Safe with secrets.** Plans hold references to secrets, never the values. Output is redacted before it is stored, and raw capture stays off unless a plan turns it on.
- **Bounded spend.** Per-agent and per-run cost limits, timeouts, retries and concurrency limits are enforced by the backend, not by the agent.

## Features

- **Three runtimes:** Claude (Agent SDK), Codex (SDK or CLI) and OpenAI Agents, chosen per agent.
- **Plans as YAML:** agents with dependencies, roles, checks, setup commands and per-agent safety settings.
- **Managers that spawn workers:** a manager agent can create, steer and cancel worker agents at run time.
- **MCP servers:** pass external MCP servers to agents, with credentials resolved from the worker environment.
- **Resume, not restart:** retries reuse the provider's session when it exposes one.
- **Triggers:** GitHub webhooks, reusable templates, recurring schedules and a Redis submission queue.
- **One backend, three clients:** the CLI, the Python API and the HTTP API all submit to and read from the same services.
- **Observability:** OpenTelemetry export, a redacted trace mirror in Postgres, Prometheus metrics and live event streams.
- **Pull requests:** open and merge a PR from an agent's branch with `spawnd pr create` and `spawnd pr merge`.

## Install

spawnd needs Python 3.10 or later, Postgres and Redis.

```bash
git clone https://github.com/fntune/spawnd
cd spawnd
pip install -e '.[deployed,sdk,codex,openai,telemetry]'
```

Install only the runtime extras you use: `sdk` for Claude, `codex` for Codex, `openai` for OpenAI Agents.

## Quick start

This walk-through uses a local Postgres and Redis and the built-in mock runtime, so it needs no provider keys.

```bash
export SPAWND_DATABASE_URL='postgresql+psycopg://user:pass@localhost:5432/spawnd'
export SPAWND_REDIS_URL='redis://localhost:6379/0'

cd /path/to/your/repo

# Submit a one-agent run and create the schema on first use
spawnd run -p "Say hello" --run-id hello-1 --create-schema

# Claim and execute it with the mock runtime and in-memory artifacts
spawnd worker --once --mock --in-memory-artifacts

# See what happened
spawnd status hello-1
spawnd events hello-1
```

For real runs, drop `--mock`, configure object storage for artifacts (any S3-compatible store) and set the runtime credentials for the agents you use. See [deployment](docs/deployment.md) for the full environment.

## Run the whole stack

`docker-compose.yml` starts Postgres, Redis, MinIO, an OpenTelemetry collector, the API, a worker, the submission drainer, the scheduler and the outbox relay:

```bash
cp .env.example .env
$EDITOR .env
docker compose up
```

The bundled worker runs Codex inside the container boundary, so set `SPAWND_CODEX_AUTH_DIR` in `.env` to a directory holding your Codex `auth.json`, and set `SPAWND_GITHUB_TOKEN` if agents should push branches. On Podman hosts, use `deploy/podman/up.sh` instead.

## Write a plan

```yaml
name: parser-cleanup
defaults:
  runtime: claude
  max_cost_usd: 2.0
agents:
  - name: parser
    prompt: Improve the parser's error messages.
    check: pytest tests/test_parser.py
  - name: reviewer
    use_role: reviewer
    depends_on: [parser]
    prompt: Review the parser change and report risks.
```

```bash
spawnd run -f plan.yaml --source-repo "$PWD" --source-ref origin/main
```

The built-in `reviewer` role is read-only by default. `spawnd roles` lists the others.

## Use it from Python

```python
from spawnd import agent, run

run(
    [agent("parser", "Improve parser diagnostics", check="pytest tests/test_parser.py")],
    repository=repo,
    coordinator=coordinator,
    source_repo="/repo",
    source_ref="origin/main",
)
```

## HTTP API

```bash
spawnd serve --host 0.0.0.0 --port 8765
```

`POST /runs` accepts a plan as JSON. Every route except health, readiness, metrics and GitHub webhooks requires `Authorization: Bearer $SPAWND_API_TOKEN`. GitHub webhooks are verified against `SPAWND_GITHUB_WEBHOOK_SECRET`.

## Inspect and control runs

```bash
spawnd status <run-id>
spawnd events <run-id>
spawnd live-events <run-id>
spawnd logs <run-id>
spawnd checks <run-id>
spawnd trace <run-id>
spawnd provenance <run-id>

spawnd cancel <run-id>
spawnd resume <run-id>
spawnd pr create <run-id> --agent parser
```

## Documentation

- [Reference](docs/reference.md): configuration, plan options, worker behavior, every CLI command and HTTP endpoint.
- [Deployment](docs/deployment.md): compose, Podman, migrations and production environment.
- [Observability schema](docs/deployed-observability-schema.md): what is recorded for each runtime.
- [Architecture plan](PLAN.md): the target contract the backend is built to.

## Development

```bash
pip install -e '.[dev]'
pytest
```

Integration tests that need Postgres are skipped unless `SPAWND_TEST_DATABASE_URL` points at a test database:

```bash
export SPAWND_TEST_DATABASE_URL='postgresql+psycopg://user:pass@localhost:5432/spawnd_test'
pytest
```

## License

MIT. See [LICENSE](LICENSE).
