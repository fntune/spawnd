# Security policy

## Report a vulnerability

Report vulnerabilities privately through GitHub: open the [Security tab](https://github.com/fntune/spawnd/security) of this repository and choose **Report a vulnerability**. Do not open a public issue, pull request or discussion for a suspected vulnerability.

Include what you found, how to reproduce it, the version or commit you tested, and the impact you expect. Leave real secrets out of the report; describe them instead.

We will acknowledge the report, keep you updated while we work on a fix, and credit you in the advisory unless you ask us not to.

## Supported versions

spawnd is pre-1.0. Fixes go into the latest release and `main`.

## Scope

spawnd runs coding agents with access to your repositories and credentials, so these are in scope:

- Agent prompts, check commands and shared context, including a secret in a prompt reaching storage, logs, telemetry, webhooks or the queue without redaction.
- Tokens and credentials: API tokens, provider keys, git credentials, `env_refs` resolution and the GitHub webhook secret.
- Worktree access: an agent reading or writing outside its own worktree, a write-capable agent running without the required isolation boundary, or one agent reaching another agent's worktree.
- The HTTP API: authentication bypass, missing authorization on a route, or GitHub webhook signature checks.
- Redaction of stored artifacts, events, trace spans and previews.
- Command policy and plan validation that can be bypassed to run commands a plan should not allow.

Out of scope: vulnerabilities in the model providers themselves, in Postgres, Redis or object storage, and issues that need an attacker who already controls the worker host or the database.
