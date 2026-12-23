from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Booking


START = "2030-01-01T10:00:00Z"
END = "2030-01-01T11:00:00Z"
MISSING_ID = 2_147_483_647


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def booking_payload(equipment_id, starts_at=START, ends_at=END):
    return {"equipment_id": equipment_id, "starts_at": starts_at, "ends_at": ends_at}


def test_booking_flow(client, equipment_ids):
    equipment_id, other_id = equipment_ids
    catalog = client.get("/equipment")
    assert catalog.status_code == 200
    assert {equipment_id, other_id} <= {item["id"] for item in catalog.json()}

    path = f"/equipment/{equipment_id}/bookings"
    assert client.get(path).json() == []

    payload = booking_payload(equipment_id)
    response = client.post("/bookings", json=payload)
    assert response.status_code == 201
    booking = response.json()
    assert booking["equipment_id"] == equipment_id
    assert datetime.fromisoformat(booking["starts_at"]) == datetime.fromisoformat(START)
    assert datetime.fromisoformat(booking["ends_at"]) == datetime.fromisoformat(END)
    assert datetime.fromisoformat(booking["created_at"]).tzinfo is not None
    assert booking["cancelled_at"] is None
    assert client.get(path).json() == [booking]

    overlap = booking_payload(equipment_id, "2030-01-01T10:30:00Z", "2030-01-01T11:30:00Z")
    assert client.post("/bookings", json=overlap).status_code == 409

    adjacent = booking_payload(equipment_id, "2030-01-01T13:00:00+02:00", "2030-01-01T14:00:00+02:00")
    assert client.post("/bookings", json=adjacent).status_code == 201
    assert client.post("/bookings", json=booking_payload(other_id)).status_code == 201

    cancellation_path = f"/bookings/{booking['id']}/cancel"
    cancelled = client.post(cancellation_path)
    assert cancelled.status_code == 200
    assert cancelled.json()["cancelled_at"] is not None
    assert client.post(cancellation_path).json() == cancelled.json()
    assert client.post("/bookings", json=payload).status_code == 201

    history = client.get(path).json()
    assert len(history) == 3
    assert history[0] == cancelled.json()
    assert sum(item["cancelled_at"] is None for item in history) == 2


@pytest.mark.parametrize("invalid_fields", [
    {"starts_at": "2030-01-01T10:00:00"},
    {"starts_at": 1893492000},
    {"starts_at": "1893492000"},
    {"ends_at": START},
    {"ends_at": "2030-01-01T11:00:00+02:00"},
    {"equipment_id": 0},
    {"equipment_id": True},
    {"equipment_id": "1"},
])
def test_invalid_booking(client, invalid_fields):
    payload = booking_payload(1) | invalid_fields
    assert client.post("/bookings", json=payload).status_code == 422


def test_missing_records(client):
    assert client.get(f"/equipment/{MISSING_ID}/bookings").status_code == 404
    assert client.post("/bookings", json=booking_payload(MISSING_ID)).status_code == 404
    assert client.post(f"/bookings/{MISSING_ID}/cancel").status_code == 404


@pytest.mark.parametrize("request_count", [2, 8])
def test_concurrent_booking_requests(client, engine, equipment_ids, request_count):
    equipment_id = equipment_ids[0]
    barrier = Barrier(request_count)

    def reserve():
        barrier.wait(timeout=10)
        return client.post("/bookings", json=booking_payload(equipment_id)).status_code

    with ThreadPoolExecutor(max_workers=request_count) as executor:
        requests = [executor.submit(reserve) for _ in range(request_count)]
        assert sorted(request.result(timeout=20) for request in requests) == [201] + [409] * (request_count - 1)

    with Session(engine) as session:
        count = session.scalar(select(func.count()).select_from(Booking).where(Booking.equipment_id == equipment_id))
        assert count == 1


def test_concurrent_cancellation_requests(client, equipment_ids):
    created = client.post("/bookings", json=booking_payload(equipment_ids[0]))
    assert created.status_code == 201
    booking_id = created.json()["id"]
    barrier = Barrier(2)

    def cancel():
        barrier.wait(timeout=10)
        return client.post(f"/bookings/{booking_id}/cancel")

    with ThreadPoolExecutor(max_workers=2) as executor:
        requests = [executor.submit(cancel) for _ in range(2)]
        first, second = [request.result(timeout=20) for request in requests]

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert first.json()["cancelled_at"] is not None


def test_concurrent_booking_and_cancellation(client, engine, equipment_ids):
    equipment_id = equipment_ids[0]
    created = client.post("/bookings", json=booking_payload(equipment_id))
    assert created.status_code == 201
    booking_id = created.json()["id"]
    barrier = Barrier(2)

    def reserve():
        barrier.wait(timeout=10)
        return client.post("/bookings", json=booking_payload(equipment_id))

    def cancel():
        barrier.wait(timeout=10)
        return client.post(f"/bookings/{booking_id}/cancel")

    with ThreadPoolExecutor(max_workers=2) as executor:
        reservation = executor.submit(reserve)
        cancellation = executor.submit(cancel)
        reservation_result = reservation.result(timeout=20)
        cancellation_result = cancellation.result(timeout=20)

    assert cancellation_result.status_code == 200
    assert reservation_result.status_code in (201, 409)
    if reservation_result.status_code == 409:
        assert client.post("/bookings", json=booking_payload(equipment_id)).status_code == 201

    with Session(engine) as session:
        bookings = session.scalars(select(Booking).where(Booking.equipment_id == equipment_id)).all()
        assert len(bookings) == 2
        assert sum(booking.cancelled_at is None for booking in bookings) == 1
