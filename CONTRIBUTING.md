# Contributing to spawnd

Thanks for helping. This page covers the development setup, the tests and what a pull request needs.

## Set up

```bash
git clone https://github.com/fntune/spawnd    # or your fork
cd spawnd
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'                       # every runtime plus the test tools
```

The `dev` extra needs Python 3.11 or later.

## Run the tests

```bash
pytest    # unit tests; tests that need Postgres are skipped
```

Tests that need Postgres run when `SPAWND_TEST_DATABASE_URL` points at a database they may wipe. Each test drops and recreates the schema, so never point it at a database you care about.

```bash
docker compose up -d postgres    # or any Postgres 16 you can throw away
export SPAWND_TEST_DATABASE_URL='postgresql+psycopg://spawnd:spawnd@localhost:54329/spawnd'
pytest                           # the full suite
```

Redis is replaced by `fakeredis` in the tests, so you do not need a Redis server. CI runs the full suite against a Postgres service on every pull request.

## Make a change

- Read `AGENTS.md` first. It describes where state lives and which module owns what. New state transitions belong in `spawnd/state/`, not in a parallel path.
- Keep changes small and focused, with a test that fails without the change.
- Never put a real secret in a test, fixture, plan or log. Use obviously fake values.
- Anything that writes prompts, output, events or attributes to Postgres, Redis, object storage, telemetry or webhooks must go through the helpers in `spawnd/artifacts/redaction.py`.
- Add a line under `Unreleased` in `CHANGELOG.md` for anything a user would notice.

## Open a pull request

Fill in the pull request template: what changed, why, and how you tested it. Say if you could not run the Postgres tests. A maintainer reviews every pull request before it is merged.

## Report a vulnerability

Do not open a public issue. Follow [SECURITY.md](SECURITY.md).
