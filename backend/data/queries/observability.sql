SELECT agent, COUNT(*) AS calls, AVG(latency_ms) AS avg_ms,
       SUM(input_tokens + output_tokens) AS tokens, SUM(cost_usd) AS cost
FROM trace_events WHERE event_type = 'llm_call' GROUP BY agent;

SELECT name, COUNT(*) AS uses FROM trace_events
WHERE event_type = 'tool_call' GROUP BY name ORDER BY uses DESC;