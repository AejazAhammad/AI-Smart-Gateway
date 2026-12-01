import sqlite3

DB_NAME = "gateway.db"


def get_connection():
    return sqlite3.connect(DB_NAME)


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS request_logs (
            request_id TEXT PRIMARY KEY,
            message TEXT NOT NULL,
            latency_ms REAL,
            status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    
    existing_columns = [
        column[1] for column in cursor.execute(
            "PRAGMA table_info(request_logs)"
        ).fetchall()
    ]

    new_columns = {
        "prompt_tokens": "INTEGER DEFAULT 0",
        "completion_tokens": "INTEGER DEFAULT 0",
        "total_tokens": "INTEGER DEFAULT 0",
        "estimated_cost": "REAL DEFAULT 0"
    }

    for column, datatype in new_columns.items():
        if column not in existing_columns:
            cursor.execute(
                f"ALTER TABLE request_logs ADD COLUMN {column} {datatype}"
            )

    conn.commit()
    conn.close()


def save_request(
    request_id,
    message,
    latency_ms,
    status,
    prompt_tokens=0,
    completion_tokens=0,
    total_tokens=0,
    estimated_cost=0.0
):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO request_logs (
            request_id,
            message,
            latency_ms,
            status,
            prompt_tokens,
            completion_tokens,
            total_tokens,
            estimated_cost
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        request_id,
        message,
        latency_ms,
        status,
        prompt_tokens,
        completion_tokens,
        total_tokens,
        estimated_cost
    ))

    conn.commit()
    conn.close()


def get_recent_requests(limit=20, status=None):
    conn = get_connection()
    cursor = conn.cursor()

    if status:
        cursor.execute("""
            SELECT * FROM request_logs
            WHERE status = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (status, limit))
    else:
        cursor.execute("""
            SELECT * FROM request_logs
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))

    records = cursor.fetchall()
    conn.close()

    return records
def get_usage_summary():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*),
            SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END),
            SUM(prompt_tokens),
            SUM(completion_tokens),
            SUM(total_tokens),
            SUM(estimated_cost)
        FROM request_logs
    """)

    record = cursor.fetchone()
    conn.close()

    return {
        "total_requests": record[0] or 0,
        "successful_requests": record[1] or 0,
        "failed_requests": record[2] or 0,
        "prompt_tokens": record[3] or 0,
        "completion_tokens": record[4] or 0,
        "total_tokens": record[5] or 0,
        "estimated_cost": round(record[6] or 0, 10)
    }
def get_request_usage(request_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            request_id,
            status,
            latency_ms,
            prompt_tokens,
            completion_tokens,
            total_tokens,
            estimated_cost,
            created_at
        FROM request_logs
        WHERE request_id = ?
    """, (request_id,))

    record = cursor.fetchone()
    conn.close()

    if record is None:
        return None

    return {
        "request_id": record[0],
        "status": record[1],
        "latency_ms": record[2],
        "prompt_tokens": record[3],
        "completion_tokens": record[4],
        "total_tokens": record[5],
        "estimated_cost": record[6],
        "created_at": record[7]
    }