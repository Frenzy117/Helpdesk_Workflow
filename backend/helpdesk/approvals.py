from .database import get_connection

def list_pending():
    with get_connection() as conn:
        rows = conn.execute('''SELECT r.id, r.employee_id, u.full_name, r.software_name, r.justification, r.requested_at FROM access_requests r JOIN users u ON u.employee_id = r.employee_id WHERE r.status = ? ORDER BY r.id''',('pending',),).fetchall()
        return [dict(r) for r in rows]

def decide_request(request_id, admin_id, approve):
    '''Approve or deny a pending access request. Only IT admins may decide.'''
    with get_connection() as conn:
        admin = conn.execute('SELECT role FROM users WHERE employee_id = ?', (admin_id,)).fetchone()
        if admin is None or admin['role'] != 'it_admin':
            raise PermissionError('Only IT admins can decide access requests.')
        req = conn.execute('SELECT employee_id, software_name FROM access_requests WHERE id = ? AND status = ?',(request_id, 'pending'),).fetchone()
        if req is None:
            raise ValueError('Request not found or already decided.')
        conn.execute('UPDATE access_requests SET status = ?, decided_by = ?, decided_at = CURRENT_TIMESTAMP WHERE id = ?', ('approved' if approve else 'denied', admin_id, request_id),)
        if approve:
            conn.execute('INSERT OR IGNORE INTO permissions (employee_id, resource, level) VALUES (?,?,?)',(req['employee_id'], req['software_name'], 'write'),)
            