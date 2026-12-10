import asyncio
import json
import os
import sys
import time

from groq import AsyncGroq, RateLimitError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .authorization import authorize
from .database import BASE_DIR
from .observability import log_event

MODEL = os.environ['MODEL']
MAX_STEPS = 6
COST_PER_1K_INPUT = float(os.environ['COST_PER_1K_INPUT'])
COST_PER_1K_OUTPUT = float(os.environ['COST_PER_1K_OUTPUT'])

from groq import BadRequestError, RateLimitError

import dataclasses


def calculate_cost(input_tokens, output_tokens):
    return (
        input_tokens / 1000 * COST_PER_1K_INPUT
        + output_tokens / 1000 * COST_PER_1K_OUTPUT
    )


def extract_text(obj):
    '''Collect every text value found anywhere inside an MCP tool result.'''
    if hasattr(obj, 'model_dump'):
        obj = obj.model_dump()
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        obj = dataclasses.asdict(obj)
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == 'text' and isinstance(value, str):
                found.append(value)
            else:
                found.extend(extract_text(value))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            found.extend(extract_text(item))
    return found


async def chat_with_retry(client, **kwargs):
    '''Call the model. Wait on rate limits, and relax a forced tool call if the model cannot comply.'''
    for attempt in range(4):
        try:
            return await client.chat.completions.create(**kwargs)
        except RateLimitError:
            await asyncio.sleep(2 ** (attempt + 1))
        except BadRequestError as exc:
            if 'tool_use_failed' in str(exc) and kwargs.get('tool_choice') == 'required':
                kwargs['tool_choice'] = 'auto'
                continue
            raise
    raise RuntimeError('Groq rate limit still exceeded after retries.')

async def tool_loop(agent_name, session_id, messages, tools, call_tool, require_tool=False):
    '''Ask the model, run requested tools, repeat until it answers in plain text.'''
    client = AsyncGroq(api_key=os.environ['GROQ_API_KEY'])
    last_input = messages[-1]['content']
    for step in range(MAX_STEPS):
        started = time.perf_counter()
        choice = 'required' if (require_tool and step == 0) else 'auto'
        response = await chat_with_retry(
            client, model=MODEL, messages=messages, tools=tools,
            tool_choice=choice, temperature=0,
        )
        elapsed = int((time.perf_counter() - started) * 1000)
        usage = response.usage
        tokens_in = usage.prompt_tokens if usage else 0
        tokens_out = usage.completion_tokens if usage else 0
        cost = calculate_cost(tokens_in, tokens_out)
        message = response.choices[0].message
        log_event(session_id,agent_name,'llm_call',MODEL, last_input, message.content or '', elapsed, tokens_in, tokens_out, cost)
        entry = {
            'role': 'assistant', 
            'content': message.content or ''
        }
        if message.tool_calls:
            entry['tool_calls'] = [
                {
                    'id': c.id,
                    'type': 'function',
                    'function': {
                        'name': c.function.name, 
                        'arguments': c.function.arguments
                    }
                }
                for c in message.tool_calls
            ]
        messages.append(entry)
        if not message.tool_calls:
            return message.content or ''

        for call in message.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or '{}') 
            except json.JSONDecodeError:
                args = {}
            output = await call_tool(name, args)
            messages.append({
                'role': 'tool',
                'tool_call_id': call.id,
                'content': output
            })
            last_input = output
    return 'I could not finish this request. Please try rephrasing it.'

class Agent:
    def __init__(self, name, system_prompt, server_module):
        self.name = name
        self.system_prompt = system_prompt
        self.server_module = server_module
        self.session = None
        self.tools = []
        self.tool_params = {}

    async def connect(self, stack):
        '''Start the MCP server as a subprocess and load its tool list.'''
        params = StdioServerParameters(
            command=sys.executable,
            args=['-m', self.server_module],
            env=dict(os.environ),
            cwd=str(BASE_DIR.parent),
        )
        read, write = await stack.enter_async_context(stdio_client(params))
        self.session = await stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        listed = await self.session.list_tools()
        for tool in listed.tools:
            self.tools.append({
                'type': 'function',
                'function': {
                    'name': tool.name,
                    'description': tool.description or '',
                    'parameters': tool.input_schema,
                },
            })
            self.tool_params[tool.name] = set(tool.input_schema.get('properties',{}))

    async def run(self, request, user, session_id): 
        system = (
            f'{self.system_prompt} The signed-in employee has ID {user.employee_id}. '
            'Use that ID for any employee_id argument unless the request names another employee.'
        )
        messages = [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': request},
        ]
        async def call_tool(name, args):
            return await self.call_mcp_tool(name, args, user, session_id)

        return await tool_loop(self.name, session_id, messages, self.tools, call_tool, require_tool=True)

    async def call_mcp_tool(self, name, args, user, session_id):
        args, error = authorize(user, name, args, self.tool_params.get(name, set()))
        started = time.perf_counter()
        if error:
            output = json.dumps({'success': False, 'error': error})
        else: 
            try:
                result = await self.session.call_tool(name, arguments=args)
                print('RAW RESULT', name, repr(result), file=sys.stderr)
                texts = extract_text(result)
                if texts:
                    output = ' '.join(texts)
                else:
                    dumped = result.model_dump() if hasattr(result, 'model_dump') else str(result)
                    output = json.dumps(dumped, default=str)
            except Exception as exc:
                output = json.dumps({'success': False, 'error': f'Tool failed: {exc}'})
        elapsed = int((time.perf_counter() - started) * 1000)
        log_event(session_id, self.name, 'tool_call', name, json.dumps(args), output, elapsed)
        return output