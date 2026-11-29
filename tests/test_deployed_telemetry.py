"""Tests for deployed telemetry mirroring."""
from spawnd.config import ResolvedTelemetryConfig
from spawnd.observability.telemetry import TelemetryRecorder
from spawnd.models.specs import AgentSpec, PlanSpec
from tests.deployed_helpers import make_repo


def test_telemetry_recorder_mirrors_redacted_span():
    repo = make_repo()
    repo.create_run(PlanSpec(name='deploy', agents=[AgentSpec(name='a', prompt='task')]), 'run-1')
    recorder = TelemetryRecorder(
        ResolvedTelemetryConfig(enabled=False, exporter='none', capture='full', failure_policy='degrade'),
        repository=repo,
    )
    with recorder.span('spawnd.agent', run_id='run-1', agent='a', attributes={'api_key': 'secret', 'safe': 'value'}) as span:
        span.add_event('step', {'token': 'secret', 'ok': True})
    spans = repo.fetch_trace_spans('run-1')
    assert len(spans) == 1
    assert spans[0]['attributes']['api_key'] == '<redacted>'
    assert spans[0]['events'][0]['attributes']['token'] == '<redacted>'


def test_telemetry_recorder_redacts_secrets_inside_attribute_values():
    repo = make_repo()
    repo.create_run(PlanSpec(name='deploy', agents=[AgentSpec(name='a', prompt='task')]), 'run-1')
    recorder = TelemetryRecorder(
        ResolvedTelemetryConfig(enabled=False, exporter='none', capture='full', failure_policy='degrade'),
        repository=repo,
    )
    with recorder.span('spawnd.check', run_id='run-1', agent='a', attributes={'command': 'API_TOKEN=fake-token-value pytest'}) as span:
        span.set_error('clone failed for https://user:fake-password@git.example.test/repo.git')
    spans = repo.fetch_trace_spans('run-1')
    assert spans[0]['attributes']['command'] == 'API_TOKEN=<redacted> pytest'
    assert 'fake-token-value' not in str(spans)
    assert 'fake-password' not in str(spans)
