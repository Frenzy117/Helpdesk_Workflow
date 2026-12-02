import asyncio
import uuid

import streamlit as st

from helpdesk.approvals import decide_request, list_pending
from helpdesk.authorization import UserContext
from helpdesk.coordinator import handle_message
from helpdesk.database import get_connection

st.set_page_config(page_title='IT Helpdesk Assistant', layout='wide')

with get_connection() as conn:
    users = [dict(r) for r in conn.execute(
        'SELECT employee_id, full_name, role FROM users WHERE status = ? ORDER BY employee_id', ('active',))]
    labels = {u['employee_id']: u['full_name'] + ' (' + u['role'] + ')' for u in users}
    st.sidebar.title('Sign in')
current = st.sidebar.selectbox('Employee', list(labels), format_func=lambda e: labels[e])
role = next(u['role'] for u in users if u['employee_id'] == current)
user = UserContext(current, role)

# A new sign-in starts a fresh chat session.
if st.session_state.get('signed_in_as') != current:
    st.session_state.signed_in_as = current
    st.session_state.session_id = uuid.uuid4().hex
    st.session_state.chat = []

chat_tab, approvals_tab, dashboard_tab = st.tabs(['Chat', 'Approvals', 'Dashboard'])

with chat_tab:
    for item in st.session_state.chat:
        with st.chat_message(item['role']):
            st.write(item['content'])
    text = st.chat_input('Ask about passwords, devices, software or policies')
    if text:
        st.session_state.chat.append({'role': 'user', 'content': text})
        with st.chat_message('user'):
            st.write(text)
        with st.chat_message('assistant'):
            with st.spinner('Working on it...'):
                try:
                    reply = asyncio.run(handle_message(st.session_state.session_id, user, text))
                except Exception as exc:
                    reply = 'Something went wrong while handling that request: ' + str(exc)
            st.write(reply)
        st.session_state.chat.append({'role': 'assistant', 'content': reply})

with approvals_tab:
    if role != 'it_admin':
        st.info('Only IT admins can review access requests. Sign in as Dave Okafor to try it.')
    else:
        pending = list_pending()
        if not pending:
            st.success('No pending requests.')
        for req in pending:
            left, mid, right = st.columns([5, 1, 1])
            left.write(req['full_name'] + ' requests ' + req['software_name']
                       + '. Reason: ' + (req['justification'] or 'none given'))
            if mid.button('Approve', key='approve' + str(req['id'])):
                decide_request(req['id'], current, True)
                st.rerun()
            if right.button('Deny', key='deny' + str(req['id'])):
                decide_request(req['id'], current, False)
                st.rerun()

with dashboard_tab:
    with get_connection() as conn:
        totals = conn.execute(
            'SELECT COUNT(*) AS calls, COALESCE(AVG(latency_ms), 0) AS avg_ms, '
            'COALESCE(SUM(input_tokens + output_tokens), 0) AS tokens, COALESCE(SUM(cost_usd), 0) AS cost '
            'FROM trace_events WHERE event_type = ?', ('llm_call',)).fetchone()
        tools = [dict(r) for r in conn.execute(
            'SELECT agent, name, COUNT(*) AS uses, ROUND(AVG(latency_ms)) AS avg_ms FROM trace_events '
            'WHERE event_type = ? GROUP BY agent, name ORDER BY uses DESC', ('tool_call',))]
        recent = [dict(r) for r in conn.execute(
            'SELECT created_at, agent, event_type, name, latency_ms, input_tokens, output_tokens '
            'FROM trace_events ORDER BY id DESC LIMIT 50')]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric('Model calls', totals['calls'])
    c2.metric('Avg latency (ms)', round(totals['avg_ms']))
    c3.metric('Total tokens', totals['tokens'])
    c4.metric('Cost (USD)', round(totals['cost'], 4))
    st.subheader('Tool usage')
    st.dataframe(tools)
    st.subheader('Recent events')
    st.dataframe(recent)