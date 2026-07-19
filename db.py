import sqlite3
import json

conn = sqlite3.connect("nightwatch.db", check_same_thread=False)
conn.row_factory = sqlite3.Row

def init_db():
    conn.execute('''CREATE TABLE IF NOT EXISTS alerts (
        id TEXT PRIMARY KEY,
        repo TEXT,
        text TEXT,
        status TEXT,
        action TEXT,
        trace TEXT,
        tokens INTEGER,
        model TEXT,
        logs TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS state (
        id INTEGER PRIMARY KEY,
        successes INTEGER,
        total INTEGER
    )''')
    # Default state: 1 out of 10 successes (10% trust initially)
    conn.execute("INSERT OR IGNORE INTO state (id, successes, total) VALUES (1, 1, 10)")
    conn.commit()

def add_alert(id, repo, text):
    conn.execute("INSERT OR REPLACE INTO alerts (id, repo, text, status, logs) VALUES (?, ?, ?, 'processing', '[]')", (id, repo, text))
    conn.commit()

def append_log(id, msg):
    row = conn.execute("SELECT logs FROM alerts WHERE id=?", (id,)).fetchone()
    if row:
        logs = json.loads(row['logs']) if row['logs'] else []
        logs.append(msg)
        conn.execute("UPDATE alerts SET logs=? WHERE id=?", (json.dumps(logs), id))
        conn.commit()

def update_alert(id, status=None, action=None, trace=None, tokens=None, model=None):
    # Only update the fields that are provided
    query = "UPDATE alerts SET "
    params = []
    
    updates = []
    if status is not None:
        updates.append("status=?")
        params.append(status)
    if action is not None:
        updates.append("action=?")
        params.append(action)
    if trace is not None:
        updates.append("trace=?")
        params.append(json.dumps(trace))
    if tokens is not None:
        updates.append("tokens=?")
        params.append(tokens)
    if model is not None:
        updates.append("model=?")
        params.append(model)
        
    if not updates: return
    
    query += ", ".join(updates) + " WHERE id=?"
    params.append(id)
    
    conn.execute(query, tuple(params))
    conn.commit()

def get_alerts():
    rows = conn.execute("SELECT * FROM alerts ORDER BY timestamp DESC").fetchall()
    alerts = []
    for r in rows:
        d = dict(r)
        d['trace'] = json.loads(d['trace']) if d['trace'] else []
        d['logs'] = json.loads(d['logs']) if d['logs'] else []
        alerts.append(d)
    return alerts

import math

def get_trust():
    row = conn.execute("SELECT successes, total FROM state WHERE id=1").fetchone()
    if row and row['total'] > 0:
        s = row['successes']
        n = row['total']
        if n == 0: return 0
        z = 1.96 # 95% confidence
        phat = s / n
        numerator = phat + (z*z)/(2*n) - z * math.sqrt((phat*(1-phat)+z*z/(4*n))/n)
        denominator = 1 + (z*z)/n
        return max(0, int((numerator / denominator) * 100))
    return 0

def record_decision(success):
    val = 1 if success else 0
    conn.execute("UPDATE state SET successes = successes + ?, total = total + 1 WHERE id=1", (val,))
    conn.commit()

def add_virtual_success():
    conn.execute("UPDATE state SET successes = successes + 1, total = total + 1 WHERE id=1")
    conn.commit()
