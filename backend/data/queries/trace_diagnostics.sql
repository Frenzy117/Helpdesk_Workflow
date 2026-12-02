-- SQLite
SELECT id, event_type, name, substr(input, 1, 150) AS input, substr(output, 1, 300) AS output
FROM trace_events WHERE agent = 'policy' ORDER BY id DESC LIMIT 6;

SELECT id, agent, name,
       substr(input, 1, 120)  AS input,
       substr(output, 1, 300) AS output
FROM trace_events
WHERE event_type = 'tool_call' AND name = 'search_policy_docs'
ORDER BY id DESC LIMIT 6;

SELECT COUNT(*) FROM reset_requests WHERE employee_id = 'E1002';

SELECT COUNT(*) FROM tickets WHERE employee_id = 'E1001';

SELECT id, agent, event_type, name,
       substr(input, 1, 250)  AS input,
       substr(output, 1, 250) AS output
FROM trace_events
WHERE session_id = (SELECT session_id FROM trace_events ORDER BY id DESC LIMIT 1)
ORDER BY id;

DELETE FROM reset_requests
WHERE employee_id = 'E1004';

SELECT COUNT(*) FROM reset_requests WHERE employee_id = 'E1002';