

import sqlite3
import json
import os
from datetime import datetime

# ====================== Database Configuration ======================
DB_FOLDER = "database"
DB_NAME = "freelancer_projects.db"
DB_PATH = os.path.join(DB_FOLDER, DB_NAME)

MAX_PROJECTS = 500
CLEANUP_INTERVAL = 20  # run cleanup every N inserts

INSERT_COUNTER = 0


# ====================== INIT ======================
def init_db():
    """Create folder + table → Call once at startup"""
    os.makedirs(DB_FOLDER, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''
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

    conn.commit()
    conn.close()


# ====================== INSERT ======================
def save_project(project):
    global INSERT_COUNTER

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    try:
        c.execute('''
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
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM projects")
    total = c.fetchone()[0]

    if total > limit:
        to_delete = total - limit

        c.execute(f'''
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
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT 1 FROM projects WHERE project_id = ?", (project_id,))
    exists = c.fetchone() is not None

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
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''
        UPDATE projects
        SET processed = ?
        WHERE project_id = ?
    ''', (status, project_id))

    conn.commit()
    conn.close()


# ====================== GET UNPROCESSED ======================
def get_unprocessed_projects(limit=20):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''
        SELECT project_id, title, description, raw_data
        FROM projects
        WHERE processed = 0
        ORDER BY time_submitted DESC
        LIMIT ?
    ''', (limit,))

    rows = c.fetchall()
    conn.close()

    projects = []
    for row in rows:
        projects.append({
            "id": row[0],
            "title": row[1],
            "description": row[2],
            "data": json.loads(row[3])
        })

    return projects


# ====================== OPTIONAL: UPDATE DESCRIPTION ======================
def update_description(project_id, description):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''
        UPDATE projects
        SET description = ?
        WHERE project_id = ?
    ''', (description, project_id))

    conn.commit()
    conn.close()