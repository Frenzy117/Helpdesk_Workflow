from typing import Optional

from mcp.server.mcpserver import MCPServer

from ..database import get_connection

mcp = MCPServer('device')


@mcp.tool()
def get_device_status(employee_id: str) -> dict:
    '''Return the devices assigned to an employee with model, OS, health status and last seen time.'''
    with get_connection() as conn:
        rows = conn.execute(
            'SELECT device_id, model, os, status, last_seen FROM devices WHERE employee_id = ?',
            (employee_id,),
        ).fetchall()
    if not rows:
        return {'success': False, 'error': 'No devices are assigned to this employee.'}
    return {'success': True, 'devices': [dict(r) for r in rows]}


@mcp.tool()
def create_repair_ticket(
    employee_id: str,
    title: str,
    description: str = '',
    priority: str = 'medium',
    device_id: Optional[str] = None,
) -> dict:
    '''Open a repair ticket for a hardware or device problem. priority is low, medium or high.
    If device_id is omitted, the first device of the employee is used.'''
    if priority not in ('low', 'medium', 'high'):
        return {'success': False, 'error': 'priority must be low, medium or high.'}
    with get_connection() as conn:
        if device_id is None:
            row = conn.execute(
                'SELECT device_id FROM devices WHERE employee_id = ? LIMIT 1', (employee_id,)
            ).fetchone()
        else:
            row = conn.execute(
                'SELECT device_id FROM devices WHERE employee_id = ? AND device_id = ?',
                (employee_id, device_id),
            ).fetchone()
        if row is None:
            return {'success': False, 'error': 'No matching device found for this employee.'}
        cur = conn.execute(
            'INSERT INTO tickets (employee_id, device_id, title, description, priority) VALUES (?, ?, ?, ?, ?)',
            (employee_id, row['device_id'], title, description, priority),
        )
        conn.execute(
            'UPDATE devices SET status = ? WHERE device_id = ?', ('in_repair', row['device_id'])
        )
        return {
            'success': True,
            'ticket_id': cur.lastrowid,
            'message': f'Repair ticket {cur.lastrowid} created for device {row[0]}.',
        }


@mcp.tool()
def check_ticket_status(employee_id: str, ticket_id: Optional[int] = None) -> dict:
    '''Check repair tickets. With a ticket_id, return that ticket. Without one, return the five most recent tickets of the employee.'''
    columns = 'ticket_id, title, priority, status, updated_at'
    with get_connection() as conn:
        if ticket_id is None:
            rows = conn.execute(
                f'SELECT {columns} FROM tickets WHERE employee_id = ? ORDER BY ticket_id DESC LIMIT 5',
                (employee_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                f'SELECT {columns} FROM tickets WHERE employee_id = ? AND ticket_id = ?',
                (employee_id, ticket_id),
            ).fetchall()
    if not rows:
        return {'success': False, 'error': 'No matching tickets found.'}
    return {'success': True, 'tickets': [dict(r) for r in rows]}


if __name__ == '__main__':
    mcp.run()