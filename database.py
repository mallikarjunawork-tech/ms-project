"""SQLite database helpers and schema initialization for the Smart Event Management System."""

from datetime import date, timedelta
import os
import sqlite3


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Conference',
    event_date TEXT NOT NULL,
    event_time TEXT NOT NULL DEFAULT '09:00',
    location TEXT NOT NULL,
    capacity INTEGER NOT NULL DEFAULT 100 CHECK (capacity >= 1),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    participant_name TEXT NOT NULL,
    participant_email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    registered_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE CASCADE,
    UNIQUE (event_id, participant_email)
);

CREATE INDEX IF NOT EXISTS idx_events_date ON events (event_date);
CREATE INDEX IF NOT EXISTS idx_registrations_event_id ON registrations (event_id);
"""


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection configured with Row factory and foreign keys."""
    if db_path != ":memory:":
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str) -> None:
    """Initialize database tables and indexes if they do not exist."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def seed_sample_data(db_path: str) -> bool:
    """Insert sample events and registrations if the events table is empty.

    Returns True if sample rows were inserted, False if events already existed.
    """
    conn = get_connection(db_path)
    try:
        existing = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        if existing > 0:
            return False

        today = date.today()
        sample_events = [
            (
                "Cloud & DevOps Summit",
                "Hands-on talks covering containerization, CI/CD pipelines, and resilient cloud architecture.",
                "Conference",
                (today + timedelta(days=5)).isoformat(),
                "09:30",
                "Grand Innovation Hall, Downtown",
                120,
            ),
            (
                "Flask & SQLite Bootcamp",
                "Beginner-friendly full-stack workshop building REST APIs and interactive dashboards.",
                "Workshop",
                (today + timedelta(days=12)).isoformat(),
                "14:00",
                "TechHub Lab 3B",
                40,
            ),
            (
                "AI Builders Community Meetup",
                "Lightning demos, networking, and Q&A with local product engineers and indie makers.",
                "Meetup",
                (today + timedelta(days=20)).isoformat(),
                "18:30",
                "Skyline Co-Working Lounge",
                60,
            ),
            (
                "Modern UI Accessibility Webinar",
                "Practical techniques for responsive layouts, keyboard navigation, and inclusive design.",
                "Webinar",
                (today + timedelta(days=28)).isoformat(),
                "11:00",
                "Online (Zoom Link Sent on Registration)",
                250,
            ),
            (
                "Open Source Sprint Kickoff",
                "Collaborative bug bash and documentation sprint from last month.",
                "Networking",
                (today - timedelta(days=7)).isoformat(),
                "10:00",
                "City Library Auditorium",
                50,
            ),
        ]

        event_ids = []
        for row in sample_events:
            cursor = conn.execute(
                """
                INSERT INTO events (title, description, category, event_date, event_time, location, capacity)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            event_ids.append(cursor.lastrowid)

        sample_registrations = [
            (event_ids[0], "Aarav Sharma", "aarav.sharma@example.com", "+1-555-0101", "Interested in Kubernetes track"),
            (event_ids[0], "Maya Lin", "maya.lin@example.com", "+1-555-0102", "Speaker guest"),
            (event_ids[1], "Liam O'Connor", "liam.oconnor@example.com", "", "Bringing laptop"),
            (event_ids[1], "Priya Nair", "priya.nair@example.com", "+1-555-0104", ""),
            (event_ids[2], "Noah Patel", "noah.patel@example.com", "", "First time attending"),
            (event_ids[4], "Sofia Gomez", "sofia.gomez@example.com", "", "Contributed docs"),
        ]

        conn.executemany(
            """
            INSERT INTO registrations (event_id, participant_name, participant_email, phone, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_registrations,
        )
        conn.commit()
        return True
    finally:
        conn.close()
