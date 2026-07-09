

import sqlite3
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

# ====================== Database Configuration ======================
DB_FOLDER = "database"
DB_NAME = "freelancer_projects.db"
DB_PATH = os.path.join(DB_FOLDER, DB_NAME)

MAX_PROJECTS = 500
CLEANUP_INTERVAL = 20  # run cleanup every N inserts

INSERT_COUNTER = 0

def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r["name"] == column for r in rows)

# ====================== INIT ======================
def init_db():
    """Create folder + table → Call once at startup"""
    os.makedirs(DB_FOLDER, exist_ok=True)

    conn = _connect()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            project_id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            currency TEXT,
            budget_amount REAL,
            budget_minimum REAL,
            budget_maximum REAL,
            status TEXT,
            time_submitted INTEGER,
            client_country TEXT,
            url TEXT,
            raw_data TEXT,
            processed INTEGER DEFAULT 0,  -- 0=new, 1=analyzed, 2=bid
            first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id)
        )
    ''')

    # --- schema upgrades (idempotent) ---
    # Store analysis + bid metadata for fast querying
    if not _column_exists(conn, "projects", "decision"):
        conn.execute("ALTER TABLE projects ADD COLUMN decision TEXT")
    if not _column_exists(conn, "projects", "score"):
        conn.execute("ALTER TABLE projects ADD COLUMN score INTEGER")
    if not _column_exists(conn, "projects", "bid_attempted_at"):
        conn.execute("ALTER TABLE projects ADD COLUMN bid_attempted_at TEXT")
    if not _column_exists(conn, "projects", "bid_success_at"):
        conn.execute("ALTER TABLE projects ADD COLUMN bid_success_at TEXT")
    if not _column_exists(conn, "projects", "needs_retry"):
        conn.execute("ALTER TABLE projects ADD COLUMN needs_retry INTEGER DEFAULT 0")
    if not _column_exists(conn, "projects", "retry_count"):
        conn.execute("ALTER TABLE projects ADD COLUMN retry_count INTEGER DEFAULT 0")
    if not _column_exists(conn, "projects", "next_retry_at"):
        conn.execute("ALTER TABLE projects ADD COLUMN next_retry_at TEXT")
    if not _column_exists(conn, "projects", "last_error"):
        conn.execute("ALTER TABLE projects ADD COLUMN last_error TEXT")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS bid_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            event_type TEXT NOT NULL, -- attempt|success|failure
            amount REAL,
            decision TEXT,
            score INTEGER,
            error TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(project_id)
        )
        """
    )
    # Ensure we don't write multiple "success" events for the same project
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_bid_success_unique
        ON bid_events(project_id)
        WHERE event_type = 'success'
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_state (
            k TEXT PRIMARY KEY,
            v TEXT
        )
        """
    )

    conn.commit()
    conn.close()


# ====================== INSERT ======================
def save_project(project):
    global INSERT_COUNTER

    conn = _connect()

    try:
        conn.execute('''
            INSERT OR IGNORE INTO projects (
                project_id, title, description, currency,
                budget_amount, budget_minimum, budget_maximum,
                status, time_submitted, client_country,
                url, raw_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            project.get("project_id"),
            project.get("title"),
            project.get("description"),
            project.get("currency"),
            project.get("budget_amount"),
            project.get("budget_minimum"),
            project.get("budget_maximum"),
            project.get("status"),
            project.get("time_submitted"),
            project.get("client_country"),
            project.get("url"),
            json.dumps(project)
        ))

    except Exception as e:
        print("Insert error:", e)

    conn.commit()
    conn.close()

    INSERT_COUNTER += 1

    # 🔥 Run cleanup periodically
    if INSERT_COUNTER % CLEANUP_INTERVAL == 0:
        cleanup_old_projects()


# ====================== CLEANUP ======================
def cleanup_old_projects(limit=MAX_PROJECTS):
    conn = _connect()
    total = conn.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"]

    if total > limit:
        to_delete = total - limit

        conn.execute(f'''
            DELETE FROM projects
            WHERE project_id IN (
                SELECT project_id FROM projects
                ORDER BY first_seen ASC
                LIMIT {to_delete}
            )
        ''')

        print(f"🧹 Deleted {to_delete} old projects")

    conn.commit()
    conn.close()


# ====================== CHECK ======================
def project_exists(project_id):
    conn = _connect()
    exists = conn.execute("SELECT 1 FROM projects WHERE project_id = ?", (project_id,)).fetchone() is not None

    conn.close()
    return exists


# ====================== MARK PROCESSED ======================
def mark_processed(project_id, status=1):
    """
    status:
    0 = new
    1 = analyzed
    2 = bid placed
    """
    conn = _connect()
    conn.execute('''
        UPDATE projects
        SET processed = ?
        WHERE project_id = ?
    ''', (status, project_id))

    conn.commit()
    conn.close()


# ====================== GET UNPROCESSED ======================
def get_unprocessed_projects(limit=20):
    conn = _connect()
    try:
        rows = conn.execute('''
            SELECT project_id, title, description, raw_data
            FROM projects
            WHERE processed = 0
            ORDER BY time_submitted DESC
            LIMIT ?
        ''', (limit,)).fetchall()

        projects = []
        for row in rows:
            projects.append({
                "id": row[0],
                "title": row[1],
                "description": row[2],
                "data": json.loads(row[3])
            })
        return projects
    finally:
        conn.close()


# ====================== OPTIONAL: UPDATE DESCRIPTION ======================
def update_description(project_id, description):
    conn = _connect()
    conn.execute('''
        UPDATE projects
        SET description = ?
        WHERE project_id = ?
    ''', (description, project_id))

    conn.commit()
    conn.close()


# ====================== ANALYSIS / BID LIFECYCLE ======================
def set_project_analysis(project_id: int, decision: str, score: int) -> None:
    conn = _connect()
    conn.execute(
        """
        UPDATE projects
        SET decision = ?, score = ?, processed = 1
        WHERE project_id = ?
        """,
        (decision, score, project_id),
    )
    conn.commit()
    conn.close()


def record_bid_event(
    project_id: int,
    event_type: str,
    amount: Optional[float] = None,
    decision: Optional[str] = None,
    score: Optional[int] = None,
    error: Optional[str] = None,
) -> None:
    conn = _connect()
    conn.execute(
        """
        INSERT INTO bid_events(project_id, event_type, amount, decision, score, error, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (project_id, event_type, amount, decision, score, error, _utcnow_iso()),
    )
    conn.commit()
    conn.close()


def set_bid_attempted(project_id: int) -> None:
    conn = _connect()
    conn.execute(
        """
        UPDATE projects
        SET bid_attempted_at = COALESCE(bid_attempted_at, ?)
        WHERE project_id = ?
        """,
        (_utcnow_iso(), project_id),
    )
    conn.commit()
    conn.close()


def set_bid_success(project_id: int) -> None:
    conn = _connect()
    conn.execute(
        """
        UPDATE projects
        SET bid_success_at = COALESCE(bid_success_at, ?),
            needs_retry = 0,
            next_retry_at = NULL,
            last_error = NULL,
            processed = 2
        WHERE project_id = ?
        """,
        (_utcnow_iso(), project_id),
    )
    conn.commit()
    conn.close()


def queue_retry(project_id: int, error: str, next_retry_at: Optional[str] = None) -> None:
    conn = _connect()
    conn.execute(
        """
        UPDATE projects
        SET needs_retry = 1,
            retry_count = COALESCE(retry_count, 0) + 1,
            next_retry_at = ?,
            last_error = ?
        WHERE project_id = ?
        """,
        (next_retry_at, error, project_id),
    )
    conn.commit()
    conn.close()


def get_retry_projects(limit: int = 10, max_retries: int = 10) -> List[Dict[str, Any]]:
    conn = _connect()
    try:
        rows = conn.execute(
        """
        SELECT
            p.project_id,
            p.raw_data,
            p.description,
            p.url,
            p.client_country,
            p.decision,
            p.score,
            p.retry_count,
            p.last_error
        FROM projects p
        WHERE p.needs_retry = 1
          AND (p.next_retry_at IS NULL OR p.next_retry_at <= ?)
          AND p.bid_success_at IS NULL
          AND p.retry_count < ?
        ORDER BY COALESCE(p.next_retry_at, p.first_seen) ASC
        LIMIT ?
        """,
        (_utcnow_iso(), max_retries, limit),
    ).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "project_id": int(r["project_id"]),
                    "project": json.loads(r["raw_data"]),
                    "description": r["description"],
                    "url": r["url"],
                    "client_country": r["client_country"],
                    "decision": r["decision"],
                    "score": r["score"],
                    "retry_count": r["retry_count"] or 0,
                    "last_error": r["last_error"],
                }
            )
        return out
    finally:
        conn.close()


# ====================== DASHBOARD QUERIES ======================
def get_dashboard_summary() -> Dict[str, Any]:
    conn = _connect()
    total_projects = conn.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"]

    attempted = conn.execute(
        "SELECT COUNT(DISTINCT project_id) AS n FROM bid_events WHERE event_type='attempt'"
    ).fetchone()["n"]
    success = conn.execute(
        "SELECT COUNT(DISTINCT project_id) AS n FROM bid_events WHERE event_type='success'"
    ).fetchone()["n"]
    failure = conn.execute(
        "SELECT COUNT(*) AS n FROM bid_events WHERE event_type='failure'"
    ).fetchone()["n"]

    last_seen = conn.execute("SELECT MAX(first_seen) AS t FROM projects").fetchone()["t"]
    last_attempt = conn.execute("SELECT MAX(created_at) AS t FROM bid_events WHERE event_type='attempt'").fetchone()["t"]
    last_success = conn.execute("SELECT MAX(created_at) AS t FROM bid_events WHERE event_type='success'").fetchone()["t"]

    retry_queue_count = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM projects
        WHERE needs_retry = 1
          AND bid_success_at IS NULL
        """
    ).fetchone()["n"]
    retry_error_count = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM projects
        WHERE needs_retry = 1
          AND bid_success_at IS NULL
          AND last_error IS NOT NULL
        """
    ).fetchone()["n"]

    conn.close()

    total_projects = int(total_projects or 0)
    attempted = int(attempted or 0)
    success = int(success or 0)
    failure = int(failure or 0)

    attempt_pct = (attempted / total_projects * 100.0) if total_projects else 0.0
    success_pct = (success / total_projects * 100.0) if total_projects else 0.0

    return {
        "total_projects": total_projects,
        "bids_attempted_projects": attempted,
        "bids_success_projects": success,
        "bid_fail_events": failure,
        "retry_queue_count": int(retry_queue_count or 0),
        "retry_error_count": int(retry_error_count or 0),
        "attempt_pct": attempt_pct,
        "success_pct": success_pct,
        "last_project_seen": last_seen,
        "last_bid_attempt": last_attempt,
        "last_bid_success": last_success,
        "generated_at": _utcnow_iso(),
    }


def get_country_breakdown(limit: int = 15) -> Dict[str, List[Tuple[str, int]]]:
    conn = _connect()
    try:
        attempted_rows = conn.execute(
            """
            SELECT p.client_country AS country, COUNT(DISTINCT e.project_id) AS n
            FROM bid_events e
            JOIN projects p ON p.project_id = e.project_id
            WHERE e.event_type = 'attempt'
            GROUP BY p.client_country
            ORDER BY n DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        success_rows = conn.execute(
            """
            SELECT p.client_country AS country, COUNT(DISTINCT e.project_id) AS n
            FROM bid_events e
            JOIN projects p ON p.project_id = e.project_id
            WHERE e.event_type = 'success'
            GROUP BY p.client_country
            ORDER BY n DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        attempted = [(str(r["country"] or "??"), int(r["n"] or 0)) for r in attempted_rows]
        success = [(str(r["country"] or "??"), int(r["n"] or 0)) for r in success_rows]
        return {"attempted": attempted, "success": success}
    finally:
        conn.close()


def get_recent_bid_failures(limit: int = 50) -> List[Tuple[str, int, str, str]]:
    """Recent bid failure events: (created_at, project_id, url, error). Newest first."""
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT
                e.created_at AS created_at,
                e.project_id AS project_id,
                COALESCE(
                    NULLIF(TRIM(p.url), ''),
                    'https://www.freelancer.com/projects/' || CAST(e.project_id AS TEXT)
                ) AS url,
                COALESCE(e.error, '') AS error
            FROM bid_events e
            JOIN projects p ON p.project_id = e.project_id
            WHERE e.event_type = 'failure'
            ORDER BY e.created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        out: List[Tuple[str, int, str, str]] = []
        for r in rows:
            out.append(
                (
                    str(r["created_at"] or ""),
                    int(r["project_id"]),
                    str(r["url"] or ""),
                    str(r["error"] or ""),
                )
            )
        return out
    finally:
        conn.close()


def get_scanned_projects(limit: int = 30) -> List[Tuple[int, str, str, Optional[int], Optional[str], str]]:
    """All stored projects (newest first): (project_id, url, title, score, decision, first_seen)."""
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT
                p.project_id AS project_id,
                COALESCE(
                    NULLIF(TRIM(p.url), ''),
                    'https://www.freelancer.com/projects/' || CAST(p.project_id AS TEXT)
                ) AS url,
                COALESCE(NULLIF(TRIM(p.title), ''), '(no title)') AS title,
                p.score AS score,
                p.decision AS decision,
                COALESCE(p.first_seen, '') AS first_seen
            FROM projects p
            ORDER BY p.first_seen DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        out: List[Tuple[int, str, str, Optional[int], Optional[str], str]] = []
        for r in rows:
            sid = r["score"]
            score_val: Optional[int] = None if sid is None else int(sid)
            dec = r["decision"]
            decision_val: Optional[str] = None if dec is None or str(dec).strip() == "" else str(dec)
            out.append(
                (
                    int(r["project_id"]),
                    str(r["url"] or ""),
                    str(r["title"] or ""),
                    score_val,
                    decision_val,
                    str(r["first_seen"] or ""),
                )
            )
        return out
    finally:
        conn.close()


def set_agent_state(key: str, value: str) -> None:
    conn = _connect()
    conn.execute(
        "INSERT INTO agent_state(k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
        (key, value),
    )
    conn.commit()
    conn.close()


def get_agent_state(key: str) -> Optional[str]:
    conn = _connect()
    row = conn.execute("SELECT v FROM agent_state WHERE k=?", (key,)).fetchone()
    conn.close()
    return None if row is None else row["v"]