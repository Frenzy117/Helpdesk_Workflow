PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    employee_id TEXT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    department  TEXT,
    role        TEXT NOT NULL DEFAULT 'employee' CHECK (role IN ('employee','manager','it_admin')),
    manager_id  TEXT REFERENCES users(employee_id),
    status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','inactive','locked'))
);

CREATE TABLE IF NOT EXISTS reset_requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT NOT NULL REFERENCES users(employee_id),
    token       TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at  TEXT NOT NULL,
    used        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS software_catalog (
    software_name     TEXT PRIMARY KEY,
    description       TEXT,
    requires_approval INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS access_requests (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id   TEXT NOT NULL REFERENCES users(employee_id),
    software_name TEXT NOT NULL REFERENCES software_catalog(software_name),
    justification TEXT,
    status        TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','denied')),
    requested_at  TEXT NOT NULL DEFAULT (datetime('now')),
    decided_by    TEXT REFERENCES users(employee_id),
    decided_at    TEXT
);

CREATE TABLE IF NOT EXISTS permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT NOT NULL REFERENCES users(employee_id),
    resource    TEXT NOT NULL,
    level       TEXT NOT NULL DEFAULT 'read' CHECK (level IN ('read','write','admin')),
    granted_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (employee_id, resource)
);

CREATE TABLE IF NOT EXISTS devices (
    device_id     TEXT PRIMARY KEY,
    employee_id   TEXT NOT NULL REFERENCES users(employee_id),
    model         TEXT,
    os            TEXT,
    status        TEXT NOT NULL DEFAULT 'healthy' CHECK (status IN ('healthy','degraded','offline','in_repair')),
    last_seen     TEXT,
    purchase_date TEXT
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT NOT NULL REFERENCES users(employee_id),
    device_id   TEXT REFERENCES devices(device_id),
    title       TEXT NOT NULL,
    description TEXT,
    priority    TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low','medium','high')),
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','resolved','closed')),
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id    TEXT NOT NULL REFERENCES users(employee_id),
    leave_type     TEXT NOT NULL CHECK (leave_type IN ('vacation','sick','personal')),
    days_remaining REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (employee_id, leave_type)
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id  TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL REFERENCES users(employee_id),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    role       TEXT NOT NULL CHECK (role IN ('user','assistant','tool')),
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS shared_state (
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    key        TEXT NOT NULL,
    value      TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (session_id, key)
);

CREATE TABLE IF NOT EXISTS trace_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    TEXT REFERENCES sessions(session_id),
    agent         TEXT NOT NULL,
    event_type    TEXT NOT NULL CHECK (event_type IN ('llm_call','tool_call','error')),
    name          TEXT,
    input         TEXT,
    output        TEXT,
    latency_ms    INTEGER,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      REAL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_trace_session    ON trace_events(session_id);
CREATE INDEX IF NOT EXISTS idx_tickets_employee ON tickets(employee_id);