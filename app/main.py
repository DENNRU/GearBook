from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import create_database_engine, get_session
from app.models import Booking, Equipment
from app.schemas import BookingRead, EquipmentRead


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_database_engine()
    app.state.engine = engine
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="GearBook", lifespan=lifespan)


@app.get("/equipment", response_model=list[EquipmentRead])
def list_equipment(session: Session = Depends(get_session)):
    return session.scalars(select(Equipment).order_by(Equipment.name, Equipment.id)).all()


@app.get("/equipment/{equipment_id}/bookings", response_model=list[BookingRead])
def list_bookings(equipment_id: int, session: Session = Depends(get_session)):
    if session.get(Equipment, equipment_id) is None:
        raise HTTPException(status_code=404, detail="Equipment not found")

    return session.scalars(
        select(Booking)
        .where(Booking.equipment_id == equipment_id)
        .order_by(Booking.starts_at, Booking.id)
    ).all()
