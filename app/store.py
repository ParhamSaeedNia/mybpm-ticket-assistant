from __future__ import annotations

import sqlite3

from app.config import DATA_DIR, DB_PATH

_CREATE_TICKETS = """
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    customer_text TEXT NOT NULL,
    expert_text TEXT NOT NULL,
    searchable INTEGER NOT NULL,
    exclude_reason TEXT
)
"""


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def replace_tickets(rows: list[dict]) -> None:
    connection = connect()
    try:
        connection.execute("DROP TABLE IF EXISTS tickets")
        connection.execute(_CREATE_TICKETS)
        connection.executemany(
            """
            INSERT INTO tickets (
                id, subject, customer_text, expert_text, searchable, exclude_reason
            ) VALUES (
                :id, :subject, :customer_text, :expert_text, :searchable, :exclude_reason
            )
            """,
            rows,
        )
        connection.commit()
    finally:
        connection.close()


def load_searchable() -> dict[int, dict]:
    connection = connect()
    try:
        found = connection.execute(
            """
            SELECT id, subject, customer_text, expert_text
            FROM tickets
            WHERE searchable = 1
            """
        ).fetchall()
    finally:
        connection.close()
    return {int(row["id"]): dict(row) for row in found}
