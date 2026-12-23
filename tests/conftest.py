import pytest
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from app.config import get_database_url
from app.models import Booking, Equipment


@pytest.fixture(scope="module")
def engine():
    engine = create_engine(get_database_url())
    yield engine
    engine.dispose()


@pytest.fixture
def equipment_ids(engine):
    with Session(engine) as session, session.begin():
        equipment = [Equipment(name="Test camera"), Equipment(name="Test projector")]
        session.add_all(equipment)
        session.flush()
        ids = [item.id for item in equipment]

    yield ids

    with engine.begin() as connection:
        connection.execute(delete(Booking).where(Booking.equipment_id.in_(ids)))
        connection.execute(delete(Equipment).where(Equipment.id.in_(ids)))
