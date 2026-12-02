from mcp.server.mcpserver import MCPServer
import secrets
from datetime import datetime, timedelta

from ..database import get_connection

mcp = MCPServer("access")

@mcp.tool()
def reset_password(employee_id: str) -> dict:
    '''Reset or unlock a password. Use for any request to reset, unlock or recover a forgotten password,
    including when an IT admin asks on behalf of another employee. Call it directly.'''
    with get_connection() as conn:
        user = conn.execute(
            'SELECT email, status FROM users WHERE employee_id = ?', (employee_id,)
        ).fetchone()
        if user is None or user['status'] != 'active':
            return {'success': False, 'error': 'No active employee found with that ID.'}
        token = secrets.token_urlsafe(16)
        expires = datetime.now() + timedelta(minutes=30)
        cur = conn.execute(
            'INSERT INTO reset_requests (employee_id, token, expires_at) VALUES (?, ?, ?)',
            (employee_id, token, expires.isoformat()),
        )
        email = user['email']
        masked = email[0] + '***@' + email.split('@')[1]
        return {
            'success': True,
            'request_id': cur.lastrowid,
            'message': f'Reset link sent to {masked}. It expires in 30 minutes.',
        }

@mcp.tool()
def request_software_access(employee_id: str, software_name: str, justification: str = '') -> dict:
    '''Request access to a software tool such as Slack, Figma or VS Code. Use for any request to get,
    be given or obtain access. Call it directly, since it checks existing access and pending requests itself.'''
    with get_connection() as conn:
        item = conn.execute(
            'SELECT software_name, requires_approval FROM software_catalog WHERE lower(software_name) = lower(?)',
            (software_name,),
        ).fetchone()
        if item is None:
            names = ', '.join(r['software_name'] for r in conn.execute('SELECT software_name FROM software_catalog'))
            return {'success': False, 'error': f'Unknown software. Available: {names}'}
        name = item['software_name']
        has = conn.execute(
            'SELECT 1 FROM permissions WHERE employee_id = ? AND resource = ?', (employee_id, name)
        ).fetchone()
        if has:
            return {'success': False, 'error': f'The employee already has access to {name}.'}
        pending = conn.execute(
            'SELECT id FROM access_requests WHERE employee_id = ? AND software_name = ? AND status = ?',
            (employee_id, name, 'pending'),
        ).fetchone()
        if pending:
            pid = pending['id']
            return {'success': False, 'error': f'A request for {name} is already pending (id {pid}).'}
        if item['requires_approval']:
            cur = conn.execute(
                'INSERT INTO access_requests (employee_id, software_name, justification) VALUES (?, ?, ?)',
                (employee_id, name, justification),
            )
            return {
                'success': True,
                'status': 'pending',
                'request_id': cur.lastrowid,
                'message': f'Request for {name} submitted and waiting for IT admin approval.',
            }
        cur = conn.execute(
            'INSERT INTO access_requests (employee_id, software_name, justification, status) VALUES (?, ?, ?, ?)',
            (employee_id, name, justification, 'approved'),
        )
        conn.execute(
            'INSERT INTO permissions (employee_id, resource, level) VALUES (?, ?, ?)',
            (employee_id, name, 'write'),
        )
        return {
            'success': True,
            'status': 'approved',
            'request_id': cur.lastrowid,
            'message': f'Access to {name} was granted immediately.',
        }


@mcp.tool()
def check_permissions(employee_id: str) -> dict:
    '''Read-only lookup of what an employee can already access. Use only when asked what access someone has.
    Do not call it before reset_password or request_software_access.'''
    with get_connection() as conn:
        access = [dict(r) for r in conn.execute(
            'SELECT resource, level FROM permissions WHERE employee_id = ?', (employee_id,)
        )]
        pending = [dict(r) for r in conn.execute(
            'SELECT id, software_name FROM access_requests WHERE employee_id = ? AND status = ?', (employee_id, 'pending')
        )]
        return {
            "success": True,
            "permissions": access,
            "pending_requests": pending
        }
        

if __name__== "__main__":
    mcp.run()

    


