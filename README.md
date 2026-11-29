# spawnd

spawnd runs teams of Claude, Codex and OpenAI coding agents against your git repositories, each agent in its own worktree, and records every claim, event, check, cost and commit in Postgres.
It is for you if you want agents to work unattended on real repositories and still be able to say, afterwards, what each one did, what it cost and which commit it produced.

## Install

From PyPI, once the first release is published:

```bash
pip install 'spawnd[deployed]'    # not on PyPI yet; use the source install below until then
```

From source:

```bash
git clone https://github.com/fntune/spawnd    # get the code
cd spawnd
pip install -e '.[deployed]'                  # core, Postgres, Redis, S3 and the HTTP API
```

Add the extras for the runtimes you use: `sdk` for Claude, `codex` for Codex, `openai` for OpenAI Agents, `telemetry` for OpenTelemetry export. spawnd needs Python 3.10 or later, a Postgres database and a Redis server. CI tests Python 3.11 to 3.13, and the `codex` extra needs 3.11 or later.

## Quick start

This needs only Postgres and Redis. It uses the built-in mock runtime and in-memory artifacts, so you need no provider keys and no object storage.

```bash
docker compose up -d postgres redis    # run in the spawnd checkout, or use your own servers
export SPAWND_DATABASE_URL='postgresql+psycopg://spawnd:spawnd@localhost:54329/spawnd'
export SPAWND_REDIS_URL='redis://localhost:63799/0'

cd /path/to/your/repo                  # any git repository with at least one commit
spawnd run -p "Say hello" --check "git status" --run-id hello-1 --create-schema    # submit a one-agent run
spawnd worker --once --mock --in-memory-artifacts    # claim the agent and run it with the mock runtime
spawnd status hello-1                  # run and agent status
spawnd events hello-1                  # every recorded event
spawnd checks hello-1                  # the check command and its exit code
spawnd provenance hello-1              # the branch and commit the agent produced
```

For real runs, drop `--mock` and `--in-memory-artifacts`, set `SPAWND_ARTIFACTS_BUCKET` to an S3-compatible bucket, and give the worker the credentials for the runtimes you use. Write-capable agents only start on a worker that declares an isolation boundary with `SPAWND_RUNTIME_ISOLATION=container`, `jail` or `vm`. [Deployment](docs/deployment.md) lists the full environment.

## Run the whole stack

`docker-compose.yml` starts Postgres, Redis, MinIO, an OpenTelemetry collector, a migration job, the API, a worker, the submission drainer, the scheduler and the outbox relay.

```bash
cp .env.example .env    # set SPAWND_CODEX_AUTH_DIR, and SPAWND_GITHUB_TOKEN if agents should push
docker compose up       # the API listens on localhost:8765 with the token dev-token
```

The bundled worker runs Codex inside the container, so `SPAWND_CODEX_AUTH_DIR` must point at a directory holding your Codex `auth.json`. On Podman hosts, use `deploy/podman/up.sh` instead.

## How it works

- **Postgres is the source of truth.** Runs, agents, attempts, leases, events, checks, costs and git provenance are rows. When a worker dies mid-task, its lease expires and the agent goes back on the queue.
- **Redis only wakes workers up.** If you lose it, `spawnd reconcile` rebuilds the queue hints from Postgres.
- **One worktree per agent.** Agents never share a working tree. Each one works on its own branch, and its commits are recorded as provenance.
- **Checks next to the work.** Each agent can have a check command. Its exit code is stored with the agent's logs and provenance.
- **Secrets by reference.** Plans name secrets with `env_refs`, and workers resolve them at run time. Output is redacted before it is stored, and raw capture stays off unless a plan turns it on.
- **Limits enforced by the backend.** Per-agent and per-run cost limits, timeouts, retries and concurrency limits are applied by spawnd, not left to the agent.

Runs can also come from GitHub webhooks, reusable templates, recurring schedules or a Redis submission queue. A manager agent can spawn, steer and cancel worker agents while a run is in progress.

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
spawnd run -f plan.yaml --source-repo "$PWD" --source-ref origin/main    # submit the plan
spawnd worker --poll                                                     # keep claiming ready agents
```

The `reviewer` role is read-only. `spawnd roles` lists the others. Every plan option is in the [reference](docs/reference.md).

## Use it from Python

```python
import os

from spawnd import agent, run
from spawnd.coordination.redis import RedisCoordinator
from spawnd.state.repository import DeployedRepository

run_id = run(
    [agent("parser", "Improve parser diagnostics", check="pytest tests/test_parser.py")],
    repository=DeployedRepository.from_url(os.environ["SPAWND_DATABASE_URL"]),
    coordinator=RedisCoordinator.from_url(os.environ["SPAWND_REDIS_URL"]),
    source_repo=os.getcwd(),
)
```

## How spawnd compares

There are other ways to run several coding agents. Pick by what you need to keep when something goes wrong.

| | Durable state | Isolation per agent | Costs recorded | Checks and commits recorded |
|---|---|---|---|---|
| Claude Code subagents | In the session | Configured per session | Session total | Git history only |
| Ad-hoc worktree scripts | What you build | Worktrees | What you build | What you build |
| General workflow engines | Yes | What you build | What you build | What you build |
| spawnd | Postgres | Worktree, plus a required worker boundary for write-capable agents | Per agent and per run | Per agent, with branch and commit |

- Claude Code subagents are the simplest choice when you are at the keyboard and the work fits in one session. There is no shared queue or lease, so another machine cannot pick up the work, and nothing outside the session ties a commit to the task that produced it.
- Worktree scripts give you isolation quickly. Retries, leases, cost limits and a record of what ran are left to you.
- Workflow engines such as Temporal or Airflow give you durable execution. They do not know about agent sessions, worktrees, provider costs or commits, so you write that layer yourself.

spawnd is that layer for coding agents. It is younger than all of these, and it needs Postgres and Redis to run. Where a provider reports no cost, spawnd estimates it from token counts.

<details>
<summary>Inspect and control runs</summary>

```bash
spawnd status <run-id>          # run and agent status
spawnd events <run-id>          # recorded events
spawnd live-events <run-id>     # stream events from Redis, with Postgres replay
spawnd logs <run-id>            # runtime output from artifact storage
spawnd checks <run-id>          # check commands and exit codes
spawnd trace <run-id>           # redacted trace spans
spawnd provenance <run-id>      # branches and commits
spawnd cancel <run-id>          # cancel the run
spawnd resume <run-id>          # requeue eligible agents
spawnd pr create <run-id> --agent parser    # open a pull request from an agent's branch
```

</details>

<details>
<summary>HTTP API</summary>

```bash
spawnd serve --host 0.0.0.0 --port 8765    # serve the API
```

`POST /runs` accepts a plan as JSON. Every route except `/healthz`, `/readyz`, `/metrics` and GitHub webhooks requires `Authorization: Bearer $SPAWND_API_TOKEN`. GitHub webhooks are verified against `SPAWND_GITHUB_WEBHOOK_SECRET`. The [reference](docs/reference.md) lists every endpoint.

</details>

## Documentation

- [Reference](docs/reference.md): configuration, plan options, workers, every CLI command and HTTP endpoint.
- [Deployment](docs/deployment.md): compose, Podman, migrations and the production environment.
- [Observability schema](docs/deployed-observability-schema.md): what is recorded for each runtime.
- [Architecture plan](PLAN.md): the contract the backend is built to.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and tests, and [SECURITY.md](SECURITY.md) to report a vulnerability.

## License

MIT. See [LICENSE](LICENSE).
