from pathlib import Path

from .database import DB_PATH, get_connection, init_db

# Managers come first because users.manager_id references users.employee_id.
USERS = [
    ('E1003', 'Carol Diaz', 'carol.diaz@example.com', 'Engineering', 'manager', None, 'active'),
    ('E1004', 'Dave Okafor', 'dave.okafor@example.com', 'IT', 'it_admin', None, 'active'),
    ('E1001', 'Alice Nguyen', 'alice.nguyen@example.com', 'Engineering', 'employee', 'E1003', 'active'),
    ('E1002', 'Bob Martin', 'bob.martin@example.com', 'Sales', 'employee', 'E1003', 'active'),
    ('E1005', 'Erin Walsh', 'erin.walsh@example.com', 'Finance', 'employee', 'E1003', 'inactive'),
]
SOFTWARE = [
    ('Slack', 'Team chat', 0),
    ('VS Code', 'Code editor', 0),
    ('Figma', 'Design tool', 1),
    ('Salesforce', 'CRM', 1),
    ('Payroll Admin', 'Payroll system administration', 1),
]
PERMISSIONS = [
    ('E1001', 'Slack', 'write'), ('E1001', 'VS Code', 'write'),
    ('E1002', 'Slack', 'write'), ('E1002', 'Salesforce', 'write'),
    ('E1004', 'Admin Console', 'admin'),
]
DEVICES = [
    ('LT-1001', 'E1001', 'ThinkPad T14', 'Ubuntu 22.04', 'healthy', '2026-11-01 09:15', '2024-03-01'),
    ('LT-1002', 'E1002', 'MacBook Air M2', 'macOS 14', 'degraded', '2026-11-02 08:40', '2023-09-12'),
    ('LT-1005', 'E1005', 'Dell XPS 13', 'Windows 11', 'offline', '2026-09-15 17:05', '2022-06-20'),
]
TICKETS = [
    ('E1002', 'LT-1002', 'Battery drains quickly', 'Battery drops from 100 to 20 percent in an hour', 'medium', 'in_progress'),
]
LEAVE = [
    ('E1001', 'vacation', 12.5), ('E1001', 'sick', 5), ('E1002', 'vacation', 8),
    ('E1003', 'vacation', 15), ('E1004', 'vacation', 10),
]


def seed():
    with get_connection() as conn:
        conn.executemany('INSERT INTO users (employee_id, full_name, email, department, role, manager_id, status) VALUES (?,?,?,?,?,?,?)', USERS)
        conn.executemany('INSERT INTO software_catalog (software_name, description, requires_approval) VALUES (?,?,?)', SOFTWARE)
        conn.executemany('INSERT INTO permissions (employee_id, resource, level) VALUES (?,?,?)', PERMISSIONS)
        conn.executemany('INSERT INTO devices (device_id, employee_id, model, os, status, last_seen, purchase_date) VALUES (?,?,?,?,?,?,?)', DEVICES)
        conn.executemany('INSERT INTO tickets (employee_id, device_id, title, description, priority, status) VALUES (?,?,?,?,?,?)', TICKETS)
        conn.executemany('INSERT INTO leave_balances (employee_id, leave_type, days_remaining) VALUES (?,?,?)', LEAVE)


def reset_db():
    '''Delete the database file, recreate the tables and insert the fake data.'''
    Path(DB_PATH).unlink(missing_ok=True)
    init_db()
    seed()


if __name__ == '__main__':
    reset_db()
    print('Seeded', DB_PATH)