"""Smart Event Management System - Flask application."""

from datetime import date, datetime, timezone
import os
import re
import sqlite3
from typing import Any

from flask import Flask, g, jsonify, render_template, request

from database import get_connection, init_db, seed_sample_data


ALLOWED_CATEGORIES = (
    "Conference",
    "Workshop",
    "Meetup",
    "Webinar",
    "Networking",
    "Other",
)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

SORT_CLAUSES = {
    "date_asc": "e.event_date ASC, e.event_time ASC, e.id ASC",
    "date_desc": "e.event_date DESC, e.event_time DESC, e.id DESC",
    "registrations_desc": "registered_count DESC, e.event_date ASC",
    "title_asc": "LOWER(e.title) ASC, e.event_date ASC",
}


def serialize_event(row: sqlite3.Row) -> dict[str, Any]:
    """Convert an event SQLite row into a JSON-ready dictionary."""
    today_iso = date.today().isoformat()
    registered_count = int(row["registered_count"]) if "registered_count" in row.keys() else 0
    capacity = int(row["capacity"])
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "category": row["category"],
        "event_date": row["event_date"],
        "event_time": row["event_time"],
        "location": row["location"],
        "capacity": capacity,
        "registered_count": registered_count,
        "spots_left": max(0, capacity - registered_count),
        "is_full": registered_count >= capacity,
        "is_upcoming": row["event_date"] >= today_iso,
        "created_at": row["created_at"],
    }


def serialize_registration(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a registration SQLite row into a JSON-ready dictionary."""
    data = {
        "id": row["id"],
        "event_id": row["event_id"],
        "participant_name": row["participant_name"],
        "participant_email": row["participant_email"],
        "phone": row["phone"],
        "notes": row["notes"],
        "registered_at": row["registered_at"],
    }
    if "event_title" in row.keys():
        data["event_title"] = row["event_title"]
        data["event_date"] = row["event_date"]
    return data


def validate_event_payload(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate incoming event JSON payload."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    title = str(payload.get("title", "")).strip()
    if not title:
        return None, "Event title is required."
    if len(title) > 150:
        return None, "Event title must be 150 characters or fewer."

    location = str(payload.get("location", "")).strip()
    if not location:
        return None, "Event location is required."
    if len(location) > 200:
        return None, "Event location must be 200 characters or fewer."

    event_date = str(payload.get("event_date", "")).strip()
    if not event_date:
        return None, "Event date is required (YYYY-MM-DD)."
    try:
        date.fromisoformat(event_date)
    except ValueError:
        return None, "Invalid event_date format. Expected YYYY-MM-DD."

    event_time = str(payload.get("event_time") or "09:00").strip()
    if not TIME_PATTERN.match(event_time):
        return None, "Invalid event_time format. Expected HH:MM (24-hour)."

    category = str(payload.get("category") or "Conference").strip()
    if len(category) > 50:
        return None, "Category must be 50 characters or fewer."

    description = str(payload.get("description") or "").strip()
    if len(description) > 2000:
        return None, "Description must be 2000 characters or fewer."

    raw_capacity = payload.get("capacity", 100)
    try:
        capacity = int(raw_capacity)
    except (TypeError, ValueError):
        return None, "Capacity must be a positive integer."
    if capacity < 1 or capacity > 100000:
        return None, "Capacity must be between 1 and 100,000."

    return {
        "title": title,
        "description": description,
        "category": category,
        "event_date": event_date,
        "event_time": event_time,
        "location": location,
        "capacity": capacity,
    }, None


def validate_registration_payload(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate incoming participant registration JSON payload."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    name = str(payload.get("participant_name", "")).strip()
    if not name:
        return None, "Participant name is required."
    if len(name) > 120:
        return None, "Participant name must be 120 characters or fewer."

    email = str(payload.get("participant_email", "")).strip().lower()
    if not email or not EMAIL_PATTERN.match(email):
        return None, "A valid participant email is required."
    if len(email) > 160:
        return None, "Participant email must be 160 characters or fewer."

    phone = str(payload.get("phone") or "").strip()
    if len(phone) > 30:
        return None, "Phone number must be 30 characters or fewer."

    notes = str(payload.get("notes") or "").strip()
    if len(notes) > 500:
        return None, "Notes must be 500 characters or fewer."

    return {
        "participant_name": name,
        "participant_email": email,
        "phone": phone,
        "notes": notes,
    }, None


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    default_db = os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "events.db"))
    app.config.from_mapping(
        DATABASE=default_db,
        JSON_SORT_KEYS=False,
    )

    if test_config is not None:
        app.config.update(test_config)

    init_db(app.config["DATABASE"])

    def get_db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = get_connection(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_exception: BaseException | None = None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def fetch_event_by_id(db: sqlite3.Connection, event_id: int) -> sqlite3.Row | None:
        return db.execute(
            """
            SELECT e.*, COUNT(r.id) AS registered_count
            FROM events e
            LEFT JOIN registrations r ON r.event_id = e.id
            WHERE e.id = ?
            GROUP BY e.id
            """,
            (event_id,),
        ).fetchone()

    @app.get("/")
    def index():
        return render_template("index.html", categories=ALLOWED_CATEGORIES)

    @app.get("/health")
    def health():
        try:
            db = get_db()
            db.execute("SELECT 1").fetchone()
            return jsonify(
                {
                    "status": "healthy",
                    "database": "connected",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ), 200
        except sqlite3.Error as exc:
            return jsonify(
                {
                    "status": "unhealthy",
                    "database": "error",
                    "error": str(exc),
                }
            ), 503

    @app.get("/api/stats")
    def get_stats():
        db = get_db()
        today_iso = date.today().isoformat()

        totals = db.execute(
            """
            SELECT
                COUNT(*) AS total_events,
                COALESCE(SUM(CASE WHEN event_date >= ? THEN 1 ELSE 0 END), 0) AS upcoming_events,
                COALESCE(SUM(CASE WHEN event_date < ? THEN 1 ELSE 0 END), 0) AS past_events,
                COALESCE(SUM(capacity), 0) AS total_capacity
            FROM events
            """,
            (today_iso, today_iso),
        ).fetchone()

        reg_count = db.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]
        cat_rows = db.execute(
            "SELECT category, COUNT(*) AS count FROM events GROUP BY category ORDER BY count DESC"
        ).fetchall()

        return jsonify(
            {
                "total_events": int(totals["total_events"]),
                "upcoming_events": int(totals["upcoming_events"]),
                "past_events": int(totals["past_events"]),
                "total_registrations": int(reg_count),
                "total_capacity": int(totals["total_capacity"]),
                "categories": {row["category"]: int(row["count"]) for row in cat_rows},
            }
        ), 200

    @app.get("/api/events")
    def list_events():
        db = get_db()
        query_text = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        status = request.args.get("status", "all").strip().lower()
        sort_key = request.args.get("sort", "date_asc").strip()
        order_by = SORT_CLAUSES.get(sort_key, SORT_CLAUSES["date_asc"])

        conditions: list[str] = []
        params: list[Any] = []
        today_iso = date.today().isoformat()

        if query_text:
            like_pattern = f"%{query_text}%"
            conditions.append("(e.title LIKE ? OR e.description LIKE ? OR e.location LIKE ?)")
            params.extend([like_pattern, like_pattern, like_pattern])

        if category and category.lower() != "all":
            conditions.append("LOWER(e.category) = LOWER(?)")
            params.append(category)

        if status == "upcoming":
            conditions.append("e.event_date >= ?")
            params.append(today_iso)
        elif status == "past":
            conditions.append("e.event_date < ?")
            params.append(today_iso)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
            SELECT e.*, COUNT(r.id) AS registered_count
            FROM events e
            LEFT JOIN registrations r ON r.event_id = e.id
            {where_clause}
            GROUP BY e.id
            ORDER BY {order_by}
        """
        rows = db.execute(sql, params).fetchall()
        events = [serialize_event(row) for row in rows]
        return jsonify({"events": events, "count": len(events)}), 200

    @app.post("/api/events")
    def create_event():
        data, error = validate_event_payload(request.get_json(silent=True))
        if error:
            return jsonify({"error": error}), 400

        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO events (title, description, category, event_date, event_time, location, capacity)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["title"],
                data["description"],
                data["category"],
                data["event_date"],
                data["event_time"],
                data["location"],
                data["capacity"],
            ),
        )
        db.commit()
        created = fetch_event_by_id(db, cursor.lastrowid)
        return jsonify({"event": serialize_event(created)}), 201

    @app.get("/api/events/<int:event_id>")
    def get_event(event_id: int):
        db = get_db()
        row = fetch_event_by_id(db, event_id)
        if row is None:
            return jsonify({"error": "Event not found."}), 404

        reg_rows = db.execute(
            """
            SELECT * FROM registrations
            WHERE event_id = ?
            ORDER BY registered_at DESC, id DESC
            """,
            (event_id,),
        ).fetchall()
        return jsonify(
            {
                "event": serialize_event(row),
                "registrations": [serialize_registration(r) for r in reg_rows],
            }
        ), 200

    @app.put("/api/events/<int:event_id>")
    def update_event(event_id: int):
        db = get_db()
        existing = fetch_event_by_id(db, event_id)
        if existing is None:
            return jsonify({"error": "Event not found."}), 404

        data, error = validate_event_payload(request.get_json(silent=True))
        if error:
            return jsonify({"error": error}), 400

        current_registered = int(existing["registered_count"])
        if data["capacity"] < current_registered:
            return jsonify(
                {
                    "error": f"Capacity cannot be less than currently registered participants ({current_registered})."
                }
            ), 400

        db.execute(
            """
            UPDATE events
            SET title = ?, description = ?, category = ?, event_date = ?, event_time = ?, location = ?, capacity = ?
            WHERE id = ?
            """,
            (
                data["title"],
                data["description"],
                data["category"],
                data["event_date"],
                data["event_time"],
                data["location"],
                data["capacity"],
                event_id,
            ),
        )
        db.commit()
        updated = fetch_event_by_id(db, event_id)
        return jsonify({"event": serialize_event(updated)}), 200

    @app.delete("/api/events/<int:event_id>")
    def delete_event(event_id: int):
        db = get_db()
        cursor = db.execute("DELETE FROM events WHERE id = ?", (event_id,))
        db.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Event not found."}), 404
        return jsonify({"message": "Event deleted successfully.", "id": event_id}), 200

    @app.get("/api/events/<int:event_id>/registrations")
    def list_event_registrations(event_id: int):
        db = get_db()
        event_row = fetch_event_by_id(db, event_id)
        if event_row is None:
            return jsonify({"error": "Event not found."}), 404

        rows = db.execute(
            """
            SELECT * FROM registrations
            WHERE event_id = ?
            ORDER BY registered_at DESC, id DESC
            """,
            (event_id,),
        ).fetchall()
        return jsonify(
            {
                "event": serialize_event(event_row),
                "registrations": [serialize_registration(r) for r in rows],
            }
        ), 200

    @app.post("/api/events/<int:event_id>/registrations")
    def register_participant(event_id: int):
        db = get_db()
        event_row = fetch_event_by_id(db, event_id)
        if event_row is None:
            return jsonify({"error": "Event not found."}), 404

        data, error = validate_registration_payload(request.get_json(silent=True))
        if error:
            return jsonify({"error": error}), 400

        if int(event_row["registered_count"]) >= int(event_row["capacity"]):
            return jsonify({"error": "This event has reached full capacity."}), 400

        try:
            cursor = db.execute(
                """
                INSERT INTO registrations (event_id, participant_name, participant_email, phone, notes)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    data["participant_name"],
                    data["participant_email"],
                    data["phone"],
                    data["notes"],
                ),
            )
            db.commit()
        except sqlite3.IntegrityError:
            return jsonify({"error": "This email is already registered for this event."}), 409

        created = db.execute(
            "SELECT * FROM registrations WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return jsonify({"registration": serialize_registration(created)}), 201

    @app.get("/api/registrations")
    def list_all_registrations():
        db = get_db()
        query_text = request.args.get("q", "").strip()
        params: list[Any] = []
        where_clause = ""

        if query_text:
            like_pattern = f"%{query_text}%"
            where_clause = (
                "WHERE r.participant_name LIKE ? OR r.participant_email LIKE ? OR e.title LIKE ?"
            )
            params.extend([like_pattern, like_pattern, like_pattern])

        rows = db.execute(
            f"""
            SELECT r.*, e.title AS event_title, e.event_date AS event_date
            FROM registrations r
            JOIN events e ON e.id = r.event_id
            {where_clause}
            ORDER BY r.registered_at DESC, r.id DESC
            """,
            params,
        ).fetchall()
        registrations = [serialize_registration(r) for r in rows]
        return jsonify({"registrations": registrations, "count": len(registrations)}), 200

    @app.delete("/api/registrations/<int:registration_id>")
    def delete_registration(registration_id: int):
        db = get_db()
        cursor = db.execute("DELETE FROM registrations WHERE id = ?", (registration_id,))
        db.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Registration not found."}), 404
        return jsonify({"message": "Registration cancelled.", "id": registration_id}), 200

    @app.post("/api/demo")
    def load_demo_data():
        inserted = seed_sample_data(app.config["DATABASE"])
        if inserted:
            return jsonify({"seeded": True, "message": "Sample events and participants loaded."}), 201
        return jsonify({"seeded": False, "message": "Database already contains events."}), 200

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
