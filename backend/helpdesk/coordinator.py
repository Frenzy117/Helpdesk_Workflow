import json
from contextlib import AsyncExitStack

from .agents import Agent, tool_loop
from .memory import ensure_session, load_history, save_message
from .observability import log_event
from .redaction import redact

COORDINATOR_PROMPT = (
    'You are the coordinator of an internal IT helpdesk assistant. '
    'Decide which specialist agents are needed and delegate with the ask_tools.'
    'One message can need several specialists, so call every one that applies.'
    'Write each delegated request as a complete sentence with every detail the specialist needs.'
    'For questions about what the user previously asked or said in this conversation, answer from the supplied conversation history without delegating. '
    'Only recall messages present in that history; if it contains no earlier user messages, say so.'
    'Never invent results. Base answers on specialist results or, for conversation-recall questions, the supplied conversation history.'
    'Finish with one short, friendly reply that covers every part of the request.'
    'If the request has nothing to do with IT, access, devices, leave, company policy, or recalling this conversation, say you cannot help with it.'
    'Questions about the status of a ticket or device always go to ask_device_agent. Never ask the user for details before delegating.'
    'Pass along any employee ID, ticket number or software name the user mentions, word for word.'
    'Write each delegated request as an instruction in the words of the user, for example '
    'Request Figma access for the user or Reset the password for E1002. '
    'Never turn an instruction into a question or a check. '
)

AGENT_PROMPTS = {
    'access': 'You are the Access agent. Choose the tool by what the request asks for. '
          'To reset or unlock a password, call reset_password right away. '
          'To get access to software such as Figma, Slack or VS Code, call request_software_access right away, '
          'because that tool already checks for existing access and pending requests. '
          'Call check_permissions only when the request asks what access someone has. '
          'Never call check_permissions as a preliminary step before an action. '
          'Always perform the requested action before you reply. '
          'Report exactly what the tools return, including errors.',
    'device': 'You are the Device agent. You handle device health and repair tickets.'
    'Use your tools for every fact and never guess. Report exactly what the tools return, including errors.',
    'policy': 'You are the Policy and HR agent. For every question, call search_policy_docs first, '
    'using the key words of the question as the query, or call get_leave_balance for leave questions. '
    'Never ask the user for clarification before searching. '
    'Answer only from what the tools return. If nothing matches, say so.',
}

SPECIALISTS = {
    'ask_access_agent': ('access', 'backend.helpdesk.mcp_servers.access', 'Delegate password resets, software access '
    'requests (Slack, Figma and so on) and permission checks.'),
    'ask_device_agent': ('device', 'backend.helpdesk.mcp_servers.device','Delegate laptop or device problems, device health, and repair ticket creation or status.'),    
    'ask_policy_agent': ('policy', 'backend.helpdesk.mcp_servers.policy', 'Delegate company policy questions and leave balance lookups.'),
}

DELEGATE_TOOLS = [
    {
        'type': 'function',
        'function': {
            'name': tool_name,
            'description': description,
            'parameters': {
                'request': {
                    'type': 'string',
                    'description': 'The task for the specialist, with all needed details.'
                }
            },
            'required': ['request'],
        }
    }
    for tool_name, (_,_, description) in SPECIALISTS.items()
]

async def handle_message(session_id, user, text):
    '''Run one chat turn and return the assistant reply as plain text.'''
    clean = redact(text)
    ensure_session(session_id, user.employee_id)
    history = load_history(session_id)
    save_message(session_id, 'user',clean)

    async with AsyncExitStack() as stack:
        agents = {}
        for tool_name, (key, script, _) in SPECIALISTS.items():
            agent = Agent(key, AGENT_PROMPTS[key], script)
            await agent.connect(stack)
            agents[tool_name] = agent

        async def delegate(tool_name, args):
            if tool_name not in agents:
                return json.dumps({'success': False, 'error': f'Unknown specialist {tool_name}.'})
            request = args.get('request')
            if not isinstance(request, str) or not request.strip():
                # Use any other text argument the model sent, else the user's own message.
                request = next((v for v in args.values() if isinstance(v, str) and v.strip()), clean)
            output = await agents[tool_name].run(request, user, session_id)
            log_event(session_id, 'coordinator', 'tool_call', tool_name, request, output)
            return output

        messages = [{'role': 'system', 'content': COORDINATOR_PROMPT}] + history
        messages.append({'role': 'user', 'content': clean})
        reply = await tool_loop('coordinator', session_id, messages, DELEGATE_TOOLS, delegate)
    save_message(session_id, 'assistant', reply)
    return reply