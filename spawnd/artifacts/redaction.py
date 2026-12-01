"""Redaction helpers for durable deployed-mode provenance."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

SENSITIVE_KEY = re.compile(
    r'(token|secret|password|passwd|pwd|credential|auth|api[_-]?key|private[_-]?key|database_url|redis_url)',
    re.IGNORECASE,
)
ASSIGNMENT = re.compile(
    r"(?P<key>[A-Z0-9_]+)\s*=\s*(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s]+)",
    re.IGNORECASE,
)
BEARER_TOKEN = re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{16,}')
BARE_SECRET = re.compile(
    r'\b('
    r'sk-[A-Za-z0-9_-]{16,}|'
    r'gh[pousr]_[A-Za-z0-9_]{16,}|'
    r'xox[baprs]-[A-Za-z0-9-]{20,}|'
    r'AKIA[0-9A-Z]{16}'
    r')\b'
)
URL_CREDENTIALS = re.compile(r'(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*://)(?P<userinfo>[^/@\s]+@)')
JSON_SECRET_FIELD = re.compile(
    r'(?P<prefix>["\']?(?:token|secret|password|passwd|pwd|credential|auth|api[_-]?key|private[_-]?key)["\']?\s*:\s*)'
    r'(?P<quote>["\'])(?P<value>[^"\']*)(?P=quote)',
    re.IGNORECASE,
)


def stable_hash(value: str | bytes) -> str:
    """Return a stable SHA-256 hex digest."""

    data = value if isinstance(value, bytes) else value.encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def text_metadata(value: str) -> dict[str, Any]:
    """Return non-sensitive metadata for text without retaining the text."""

    encoded = value.encode('utf-8')
    return {'sha256': stable_hash(encoded), 'bytes': len(encoded), 'lines': value.count('\n') + (1 if value else 0)}


def redact_secrets(value: str) -> str:
    """Redact obvious secrets from text without truncating it."""

    redacted = ASSIGNMENT.sub(
        lambda match: f"{match.group('key')}=<redacted>"
        if SENSITIVE_KEY.search(match.group('key'))
        else match.group(0),
        value,
    )
    redacted = JSON_SECRET_FIELD.sub(lambda match: f"{match.group('prefix')}{match.group('quote')}<redacted>{match.group('quote')}", redacted)
    redacted = BEARER_TOKEN.sub('Bearer <redacted>', redacted)
    redacted = URL_CREDENTIALS.sub(lambda match: f"{match.group('scheme')}<redacted>@", redacted)
    return BARE_SECRET.sub('<redacted>', redacted)


def redact_freeform_text(value: str, *, limit: int = 20000) -> str:
    """Redact obvious secret assignments while preserving useful output context."""

    redacted = redact_secrets(value)
    if len(redacted) <= limit:
        return redacted
    return redacted[:limit] + f'\n[truncated {len(redacted) - limit} chars]'


def redacted_preview(value: str, limit: int = 500) -> str:
    """Return a short preview of text, redacting before cutting so no secret is split."""

    return redact_secrets(value)[:limit]


def redact_plan_text(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy of a JSON plan with secrets removed from its free-form text.

    Prompts, check commands and shared context are redacted, and raw env values
    are replaced. Deployed runs pass secrets through env_refs, so nothing here is
    needed to execute an agent.
    """

    plan = copy.deepcopy(dict(spec))
    if isinstance(plan.get('shared_context'), list):
        plan['shared_context'] = [redact_secrets(item) if isinstance(item, str) else item for item in plan['shared_context']]
    for agent in plan.get('agents') or []:
        if isinstance(agent, dict):
            redact_agent_text(agent)
    return plan


def redact_agent_text(agent: dict[str, Any]) -> dict[str, Any]:
    """Redact one JSON agent spec in place and return it."""

    for key in ('prompt', 'check'):
        if isinstance(agent.get(key), str):
            agent[key] = redact_secrets(agent[key])
    env = agent.get('env')
    if isinstance(env, dict):
        agent['env'] = {key: '<redacted>' for key in env}
    return agent


def redact_env(env: Mapping[str, str] | None) -> dict[str, Any]:
    """Describe environment variables without retaining secret values."""

    if not env:
        return {'count': 0, 'keys': [], 'sensitive_key_hashes': []}
    keys = []
    sensitive = []
    for key in sorted(env):
        if SENSITIVE_KEY.search(key):
            sensitive.append(stable_hash(key))
        else:
            keys.append(key)
    return {'count': len(env), 'keys': keys, 'sensitive_key_hashes': sensitive}


def redact_attributes(attributes: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return span/event attributes safe for Postgres and telemetry export."""

    if not attributes:
        return {}
    safe: dict[str, Any] = {}
    for key, value in attributes.items():
        if SENSITIVE_KEY.search(key):
            safe[key] = '<redacted>'
        elif isinstance(value, str):
            safe[key] = redact_secrets(value) if len(value) <= 500 else {'sha256': stable_hash(value), 'chars': len(value)}
        elif isinstance(value, bytes):
            safe[key] = {'sha256': stable_hash(value), 'bytes': len(value)}
        elif isinstance(value, Mapping):
            safe[key] = redact_attributes(value)
        elif isinstance(value, (list, tuple)):
            safe[key] = [redact_attributes({'value': item})['value'] for item in value[:50]]
        else:
            safe[key] = value
    return safe


def canonical_json_hash(value: Mapping[str, Any]) -> str:
    """Hash a JSON-serializable mapping deterministically."""

    return stable_hash(json.dumps(value, sort_keys=True, separators=(',', ':')))
