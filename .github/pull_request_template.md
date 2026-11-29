## What changed

<!-- A short description of the change. -->

## Why

<!-- The problem this solves. Link an issue if there is one. -->

## How it was tested

- [ ] `pytest` passes
- [ ] `pytest` passes with `SPAWND_TEST_DATABASE_URL` set (Postgres tests)
- [ ] New or changed behavior has a test

## Checklist

- [ ] No real secrets, tokens, hostnames or personal paths in code, tests or docs
- [ ] Anything new that stores or sends prompts, output or attributes goes through `spawnd/artifacts/redaction.py`
- [ ] `CHANGELOG.md` updated under `Unreleased` if users would notice
