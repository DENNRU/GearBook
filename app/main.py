from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import create_database_engine, get_session
from app.models import Booking, Equipment
from app.schemas import BookingCreate, BookingRead, EquipmentRead


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_database_engine()
    app.state.engine = engine
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="GearBook", lifespan=lifespan)
static_directory = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=static_directory), name="static")


@app.get("/", include_in_schema=False)
def booking_page():
    return FileResponse(static_directory / "index.html", media_type="text/html")


@app.get("/equipment", response_model=list[EquipmentRead])
def list_equipment(session: Session = Depends(get_session)):
    return session.scalars(select(Equipment).order_by(Equipment.name, Equipment.id)).all()


@app.get(
    "/equipment/{equipment_id}/bookings",
    response_model=list[BookingRead],
    responses={404: {"description": "Equipment not found"}},
)
def list_bookings(equipment_id: int, session: Session = Depends(get_session)):
    if session.get(Equipment, equipment_id) is None:
        raise HTTPException(status_code=404, detail="Equipment not found")

    return session.scalars(
        select(Booking)
        .where(Booking.equipment_id == equipment_id)
        .order_by(Booking.starts_at, Booking.id)
    ).all()


@app.post(
    "/bookings",
    response_model=BookingRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Equipment not found"},
        409: {"description": "Booking overlaps an existing reservation"},
    },
)
def create_booking(payload: BookingCreate, session: Session = Depends(get_session)):
    equipment = session.scalar(
        select(Equipment).where(Equipment.id == payload.equipment_id).with_for_update(key_share=True)
    )
    if equipment is None:
        raise HTTPException(status_code=404, detail="Equipment not found")

    booking = Booking(**payload.model_dump())
    session.add(booking)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if error.orig.sqlstate == "23P01" and error.orig.diag.constraint_name == "booking_no_overlap":
            raise HTTPException(
                status_code=409,
                detail="Equipment is already booked during this interval",
            ) from error
        raise

    session.refresh(booking)
    return booking


@app.post(
    "/bookings/{booking_id}/cancel",
    response_model=BookingRead,
    responses={404: {"description": "Booking not found"}},
)
def cancel_booking(booking_id: int, session: Session = Depends(get_session)):
    booking = session.scalar(select(Booking).where(Booking.id == booking_id).with_for_update())
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.cancelled_at is None:
        booking.cancelled_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(booking)
    return booking
