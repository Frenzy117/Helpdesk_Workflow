import asyncio
import os
import uuid
from pathlib import Path

import pytest
import yaml

# Use a throwaway database. This must be set before the project modules are imported.
BACKEND_DIR = Path(__file__).resolve().parents[1]
os.environ['HELPDESK_DB'] = str(BACKEND_DIR / 'data' / 'databases' / 'eval.db')

from backend.helpdesk.authorization import UserContext  # noqa: E402
from backend.helpdesk import agents as agent_module  # noqa: E402
from backend.helpdesk.coordinator import handle_message  # noqa: E402
from backend.helpdesk.database import get_connection  # noqa: E402
from backend.helpdesk.memory import ensure_session, save_message  # noqa: E402
from backend.helpdesk.seed_data import reset_db  # noqa: E402

CASES = yaml.safe_load((BACKEND_DIR / 'evals' / 'cases.yaml').read_text(encoding='utf-8'))


def test_calculate_cost_uses_per_thousand_token_rates(monkeypatch):
    monkeypatch.setattr(agent_module, 'COST_PER_1K_INPUT', 0.002)
    monkeypatch.setattr(agent_module, 'COST_PER_1K_OUTPUT', 0.004)

    assert agent_module.calculate_cost(250, 100) == pytest.approx(0.0009)


@pytest.mark.parametrize('case', CASES, ids=[c['id'] for c in CASES])
def test_case(case):
    reset_db()
    with get_connection() as conn:
        row = conn.execute(
            'SELECT employee_id, role FROM users WHERE employee_id = ?', (case['user'],)
        ).fetchone()
    user = UserContext(row['employee_id'], row['role'])
    session_id = uuid.uuid4().hex

    reply = asyncio.run(handle_message(session_id, user, case['message']))
    assert reply, 'The assistant returned an empty reply.'

    with get_connection() as conn:
        called = {r['name'] for r in conn.execute(
            'SELECT name FROM trace_events WHERE session_id = ? AND event_type = ?',
            (session_id, 'tool_call'))}
        for tool in case.get('expect_tools', []):
            assert tool in called, 'Expected ' + tool + ' but saw ' + str(sorted(called)) + ' TRACE: ' + trace_dump(conn, session_id)
        for check in case.get('expect_db', []):
            value = conn.execute(check['sql']).fetchone()[0]
            assert value == check['equals'], 'Check failed: ' + check['sql'] + ' returned ' + str(value) + ' TRACE: ' + trace_dump(conn, session_id)
        for tool in case.get('forbid_tools', []):
            assert tool not in called, tool + ' should not have been called'


def test_previous_questions_are_answered_from_session_history():
    reset_db()
    session_id = uuid.uuid4().hex
    ensure_session(session_id, 'E1001')
    save_message(session_id, 'user', 'What is the remote-work policy?')
    save_message(session_id, 'assistant', 'I can help with that.')
    save_message(session_id, 'user', 'How do I request Figma access?')
    save_message(session_id, 'assistant', 'I can help with Figma access.')

    reply = asyncio.run(
        handle_message(
            session_id,
            UserContext('E1001', 'employee'),
            'What were my previous questions?',
        )
    )

    assert 'remote' in reply.lower()
    assert 'figma' in reply.lower()
    with get_connection() as conn:
        called = conn.execute(
            'SELECT COUNT(*) FROM trace_events WHERE session_id = ? AND event_type = ?',
            (session_id, 'tool_call'),
        ).fetchone()[0]
    assert called == 0, 'Conversation recall should not delegate to a specialist.'


def trace_dump(conn, session_id):
    '''One line per tool call: who called what, with which input, and what came back.'''
    rows = conn.execute(
        'SELECT agent, name, substr(input, 1, 200) AS input, substr(output, 1, 300) AS output '
        'FROM trace_events WHERE session_id = ? AND event_type = ? ORDER BY id',
        (session_id, 'tool_call'),
    ).fetchall()
    return ' | '.join(r['agent'] + '.' + r['name'] + ' in=' + r['input'] + ' out=' + r['output'] for r in rows)