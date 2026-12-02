from .database import get_connection

MAX_TEXT = 4000

def log_event(session_id, agent, event_type, name, input_text='', output_text='', latency_ms = 0, input_tokens=0, output_tokens=0, cost_usd=0.0):
    with get_connection() as conn:
        conn.execute('''INSERT INTO trace_events (session_id, agent, event_type, name, input, output, latency_ms, 
        input_tokens, output_tokens, cost_usd) VALUES (?,?,?,?,?,?,?,?,?,?)''', (session_id,agent, event_type, name, str(input_text)[:MAX_TEXT],
                                                                                 str(output_text)[:MAX_TEXT], latency_ms, input_tokens, output_tokens, cost_usd),)
        