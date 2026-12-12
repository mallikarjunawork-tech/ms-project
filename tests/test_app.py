"""Automated pytest suite for the Smart Event Management System."""

from datetime import date, timedelta

import pytest

from app import create_app


@pytest.fixture()
def client(tmp_path):
    """Create a Flask test client backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_events.db"
    app = create_app({"TESTING": True, "DATABASE": str(db_file)})
    with app.test_client() as test_client:
        yield test_client


def _future_date(days: int = 10) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _past_date(days: int = 5) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _create_event(client, **overrides):
    payload = {
        "title": "Python Web Summit",
        "description": "Hands-on Flask and SQLite sessions.",
        "category": "Conference",
        "event_date": _future_date(7),
        "event_time": "10:00",
        "location": "Innovation Hall",
        "capacity": 50,
    }
    payload.update(overrides)
    return client.post("/api/events", json=payload)


def test_index_page_loads(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"EventFlow" in res.data
    assert b"Smart Event Management System" in res.data


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert "timestamp" in data


def test_create_and_get_event(client):
    create_res = _create_event(client, title="DevOps Workshop", category="Workshop", capacity=30)
    assert create_res.status_code == 201
    created = create_res.get_json()["event"]
    assert created["title"] == "DevOps Workshop"
    assert created["category"] == "Workshop"
    assert created["capacity"] == 30
    assert created["registered_count"] == 0
    assert created["spots_left"] == 30
    assert created["is_upcoming"] is True

    get_res = client.get(f"/api/events/{created['id']}")
    assert get_res.status_code == 200
    detail = get_res.get_json()
    assert detail["event"]["id"] == created["id"]
    assert detail["registrations"] == []


def test_create_event_validation_errors(client):
    # Missing title
    res1 = _create_event(client, title="   ")
    assert res1.status_code == 400
    assert "error" in res1.get_json()

    # Bad date format
    res2 = _create_event(client, event_date="12-31-2026")
    assert res2.status_code == 400

    # Invalid capacity
    res3 = _create_event(client, capacity=0)
    assert res3.status_code == 400


def test_update_event(client):
    created = _create_event(client, title="Initial Title").get_json()["event"]
    update_res = client.put(
        f"/api/events/{created['id']}",
        json={
            "title": "Updated Title",
            "description": "Updated description",
            "category": "Meetup",
            "event_date": _future_date(14),
            "event_time": "16:30",
            "location": "Main Auditorium",
            "capacity": 80,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.get_json()["event"]
    assert updated["title"] == "Updated Title"
    assert updated["category"] == "Meetup"
    assert updated["location"] == "Main Auditorium"
    assert updated["capacity"] == 80

    missing_res = client.put("/api/events/9999", json={"title": "X", "event_date": _future_date(), "location": "Y"})
    assert missing_res.status_code == 404


def test_delete_event_cascades_registrations(client):
    created = _create_event(client).get_json()["event"]
    event_id = created["id"]

    reg_res = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "Alice Doe", "participant_email": "alice@example.com"},
    )
    assert reg_res.status_code == 201

    del_res = client.delete(f"/api/events/{event_id}")
    assert del_res.status_code == 200

    assert client.get(f"/api/events/{event_id}").status_code == 404
    all_regs = client.get("/api/registrations").get_json()
    assert all_regs["count"] == 0


def test_search_and_filter_events(client):
    _create_event(client, title="Cloud Summit", category="Conference", location="Austin", event_date=_future_date(5))
    _create_event(client, title="Flask Lab", category="Workshop", location="Remote", event_date=_future_date(15))
    _create_event(client, title="Retro Meetup", category="Meetup", location="Seattle", event_date=_past_date(3))

    upcoming = client.get("/api/events?status=upcoming").get_json()
    assert upcoming["count"] == 2

    past = client.get("/api/events?status=past").get_json()
    assert past["count"] == 1
    assert past["events"][0]["title"] == "Retro Meetup"

    by_category = client.get("/api/events?category=Workshop").get_json()
    assert by_category["count"] == 1
    assert by_category["events"][0]["title"] == "Flask Lab"

    by_query = client.get("/api/events?q=Austin").get_json()
    assert by_query["count"] == 1
    assert by_query["events"][0]["title"] == "Cloud Summit"


def test_register_participant_and_duplicate_check(client):
    event = _create_event(client, capacity=5).get_json()["event"]
    event_id = event["id"]

    res1 = client.post(
        f"/api/events/{event_id}/registrations",
        json={
            "participant_name": "Jane Smith",
            "participant_email": "Jane@Example.com",
            "phone": "555-0100",
            "notes": "VIP",
        },
    )
    assert res1.status_code == 201
    reg = res1.get_json()["registration"]
    assert reg["participant_email"] == "jane@example.com"

    # Duplicate email for same event should return 409
    res_dup = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "Jane S.", "participant_email": "jane@example.com"},
    )
    assert res_dup.status_code == 409

    # Invalid email returns 400
    res_bad = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "Bob", "participant_email": "not-an-email"},
    )
    assert res_bad.status_code == 400


def test_capacity_limit_and_update_guard(client):
    event = _create_event(client, capacity=1).get_json()["event"]
    event_id = event["id"]

    first = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "User One", "participant_email": "one@example.com"},
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "User Two", "participant_email": "two@example.com"},
    )
    assert second.status_code == 400
    assert "full capacity" in second.get_json()["error"].lower()

    # Register a 2nd user after increasing capacity to 2, then test lowering capacity guard
    up_res = client.put(
        f"/api/events/{event_id}",
        json={
            "title": event["title"],
            "category": event["category"],
            "event_date": event["event_date"],
            "event_time": event["event_time"],
            "location": event["location"],
            "capacity": 2,
        },
    )
    assert up_res.status_code == 200

    second_ok = client.post(
        f"/api/events/{event_id}/registrations",
        json={"participant_name": "User Two", "participant_email": "two@example.com"},
    )
    assert second_ok.status_code == 201

    lower_res = client.put(
        f"/api/events/{event_id}",
        json={
            "title": event["title"],
            "category": event["category"],
            "event_date": event["event_date"],
            "event_time": event["event_time"],
            "location": event["location"],
            "capacity": 1,
        },
    )
    assert lower_res.status_code == 400


def test_dashboard_stats_and_cancel_registration(client):
    e1 = _create_event(client, event_date=_future_date(4), capacity=10).get_json()["event"]
    _create_event(client, event_date=_past_date(4), capacity=20)

    r1 = client.post(
        f"/api/events/{e1['id']}/registrations",
        json={"participant_name": "Sam Lee", "participant_email": "sam@example.com"},
    ).get_json()["registration"]

    stats = client.get("/api/stats").get_json()
    assert stats["total_events"] == 2
    assert stats["upcoming_events"] == 1
    assert stats["past_events"] == 1
    assert stats["total_registrations"] == 1
    assert stats["total_capacity"] == 30

    del_reg = client.delete(f"/api/registrations/{r1['id']}")
    assert del_reg.status_code == 200

    stats_after = client.get("/api/stats").get_json()
    assert stats_after["total_registrations"] == 0


def test_demo_seed_endpoint(client):
    res1 = client.post("/api/demo")
    assert res1.status_code == 201
    assert res1.get_json()["seeded"] is True

    res2 = client.post("/api/demo")
    assert res2.status_code == 200
    assert res2.get_json()["seeded"] is False
