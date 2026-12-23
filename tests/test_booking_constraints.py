from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking


START = datetime(2030, 1, 1, 10, tzinfo=timezone.utc)
END = START + timedelta(hours=1)


def test_booking_conflicts_and_cancellation(engine, equipment_ids):
    equipment_id, other_id = equipment_ids
    with Session(engine) as session, session.begin():
        booking = Booking(equipment_id=equipment_id, starts_at=START, ends_at=END)
        session.add(booking)
        session.flush()

        with pytest.raises(IntegrityError) as error, session.begin_nested():
            session.add(Booking(equipment_id=equipment_id, starts_at=START, ends_at=END))
            session.flush()
        assert error.value.orig.diag.constraint_name == "booking_no_overlap"

        adjacent_start = END.astimezone(timezone(timedelta(hours=2)))
        session.add_all([
            Booking(equipment_id=equipment_id, starts_at=adjacent_start, ends_at=END + timedelta(hours=1)),
            Booking(equipment_id=other_id, starts_at=START, ends_at=END),
        ])
        session.flush()

        booking.cancelled_at = datetime.now(timezone.utc)
        session.flush()
        session.add(Booking(equipment_id=equipment_id, starts_at=START, ends_at=END))
        session.flush()


@pytest.mark.parametrize("ends_at", [START, START - timedelta(minutes=1)])
def test_invalid_interval(engine, equipment_ids, ends_at):
    with pytest.raises(IntegrityError) as error:
        with Session(engine) as session, session.begin():
            session.add(Booking(equipment_id=equipment_ids[0], starts_at=START, ends_at=ends_at))
    assert error.value.orig.diag.constraint_name == "booking_valid_interval"


def test_concurrent_overlapping_bookings(engine, equipment_ids):
    equipment_id = equipment_ids[0]
    barrier = Barrier(2)

    def reserve():
        try:
            with Session(engine) as session, session.begin():
                session.execute(text("SET LOCAL lock_timeout = '10s'"))
                barrier.wait(timeout=10)
                session.add(Booking(equipment_id=equipment_id, starts_at=START, ends_at=END))
            return "created"
        except IntegrityError as error:
            return error.orig.diag.constraint_name

    with ThreadPoolExecutor(max_workers=1) as executor:
        with Session(engine) as session, session.begin():
            session.add(Booking(equipment_id=equipment_id, starts_at=START, ends_at=END))
            session.flush()
            request = executor.submit(reserve)
            barrier.wait(timeout=10)

        assert request.result(timeout=20) == "booking_no_overlap"

    with Session(engine) as session:
        count = session.scalar(select(func.count()).select_from(Booking).where(Booking.equipment_id == equipment_id))
        assert count == 1
