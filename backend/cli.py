import asyncio
import sys
import uuid

from backend.helpdesk.authorization import UserContext
from backend.helpdesk.coordinator import handle_message
from backend.helpdesk.database import get_connection

def load_user(employee_id): 
    with get_connection() as conn:
        row = conn.execute('SELECT employee_id, role FROM users WHERE employee_id = ?', (employee_id,)).fetchone()
        if row is None:
            raise SystemExit(f'Unknown employee {employee_id}')
        return UserContext(row['employee_id'], row['role'])

async def main(employee_id):
    user = load_user(employee_id)
    session_id = uuid.uuid4().hex
    print(f'Signed in as {user.employee_id} ({user.role}). Type quit to exit.')
    while True:
        text = input('you> ').strip()
        if text.lower() in ('quit', 'exit'):
            break
        if text:
            print('bot>', await handle_message(session_id, user, text))

if __name__ == '__main__':
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else 'E1001'))