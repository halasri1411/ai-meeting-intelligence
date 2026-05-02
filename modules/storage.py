import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.getenv("DB_PATH", "data/meetings.db")

def _get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = _get_conn()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS meetings (
            id TEXT PRIMARY KEY,
            audio_file TEXT,
            transcript TEXT,
            summary TEXT,
            status TEXT DEFAULT 'processing',
            created_at TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_id TEXT,
            task TEXT,
            owner TEXT,
            deadline TEXT,
            priority TEXT,
            status TEXT DEFAULT 'open',
            source TEXT DEFAULT 'meeting',
            assigned_at TEXT,
            FOREIGN KEY (meeting_id) REFERENCES meetings(id)
        );

        CREATE TABLE IF NOT EXISTS job_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meeting_id TEXT,
            step INTEGER,
            step_name TEXT,
            status TEXT DEFAULT 'pending',
            detail TEXT,
            updated_at TEXT,
            FOREIGN KEY (meeting_id) REFERENCES meetings(id)
        );
    """)
    conn.commit()
    conn.close()

def _now():
    return datetime.now(timezone.utc).isoformat()

# ── Meetings ────────────────────────────────────────────────────

def create_meeting(meeting_id: str, audio_file: str):
    conn = _get_conn()
    conn.execute(
        "INSERT INTO meetings (id, audio_file, status, created_at, updated_at) VALUES (?,?,?,?,?)",
        (meeting_id, audio_file, "processing", _now(), _now())
    )
    conn.commit()
    conn.close()

def update_meeting(meeting_id: str, **fields):
    if not fields:
        return
    fields["updated_at"] = _now()
    set_clause = ", ".join(f"{k}=?" for k in fields)
    values = list(fields.values()) + [meeting_id]
    conn = _get_conn()
    conn.execute(f"UPDATE meetings SET {set_clause} WHERE id=?", values)
    conn.commit()
    conn.close()

def save_meeting(meeting: dict) -> str:
    """Legacy-compatible: full insert or update."""
    mid = meeting["id"]
    conn = _get_conn()
    conn.execute("""
        INSERT INTO meetings (id, audio_file, transcript, summary, status, created_at, updated_at)
        VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
            transcript=excluded.transcript,
            summary=excluded.summary,
            status=excluded.status,
            updated_at=excluded.updated_at
    """, (
        mid,
        meeting.get("audio_file", ""),
        meeting.get("transcript", ""),
        meeting.get("summary", ""),
        meeting.get("status", "processed"),
        _now(), _now()
    ))
    conn.commit()
    conn.close()
    return mid

def get_meeting(meeting_id: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    conn.close()
    if not row:
        return None
    m = dict(row)
    m["tasks"] = get_tasks(meeting_id)
    m["steps"] = get_steps(meeting_id)
    return m

def get_all_meetings() -> list[dict]:
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM meetings ORDER BY created_at DESC").fetchall()
    conn.close()
    result = []
    for row in rows:
        m = dict(row)
        m["tasks"] = get_tasks(m["id"])
        result.append(m)
    return result

def get_latest_meeting() -> dict | None:
    conn = _get_conn()
    row = conn.execute("SELECT * FROM meetings ORDER BY created_at DESC LIMIT 1").fetchone()
    conn.close()
    if not row:
        return None
    m = dict(row)
    m["tasks"] = get_tasks(m["id"])
    return m

# ── Tasks ───────────────────────────────────────────────────────

def save_tasks(meeting_id: str, tasks: list[dict], source: str = "meeting"):
    conn = _get_conn()
    for t in tasks:
        conn.execute("""
            INSERT INTO tasks (meeting_id, task, owner, deadline, priority, status, source, assigned_at)
            VALUES (?,?,?,?,?,?,?,?)
        """, (
            meeting_id,
            t.get("task", ""),
            t.get("owner", "Unassigned"),
            t.get("deadline"),
            t.get("priority", "Medium"),
            t.get("status", "open"),
            source,
            _now()
        ))
    conn.commit()
    conn.close()

def save_tasks_from_reply(meeting_id: str, tasks: list[dict]):
    save_tasks(meeting_id, tasks, source="manager_reply")
    update_meeting(meeting_id, status="updated_with_reply")

def get_tasks(meeting_id: str) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM tasks WHERE meeting_id=?", (meeting_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ── Job Steps ───────────────────────────────────────────────────

STEP_NAMES = {
    1: "Audio received",
    2: "Transcription",
    3: "AI Analysis",
    4: "Saving",
    5: "Email"
}

def init_steps(meeting_id: str):
    conn = _get_conn()
    for step, name in STEP_NAMES.items():
        status = "done" if step == 1 else "pending"
        conn.execute("""
            INSERT INTO job_steps (meeting_id, step, step_name, status, detail, updated_at)
            VALUES (?,?,?,?,?,?)
        """, (meeting_id, step, name, status, "", _now()))
    conn.commit()
    conn.close()

def update_step(meeting_id: str, step: int, status: str, detail: str = ""):
    conn = _get_conn()
    conn.execute("""
        UPDATE job_steps SET status=?, detail=?, updated_at=?
        WHERE meeting_id=? AND step=?
    """, (status, detail, _now(), meeting_id, step))
    conn.commit()
    conn.close()

def get_steps(meeting_id: str) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM job_steps WHERE meeting_id=? ORDER BY step", (meeting_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ── Init on import ──────────────────────────────────────────────
init_db()