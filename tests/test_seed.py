from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Equipment
from app.seed import DEMO_EQUIPMENT, seed_equipment


def test_demo_equipment_seed_is_repeatable(engine):
    names = {name for name, description in DEMO_EQUIPMENT}
    with Session(engine) as session:
        existing_names = set(session.scalars(select(Equipment.name).where(Equipment.name.in_(names))))
        assert seed_equipment(session) == len(names - existing_names)
        assert seed_equipment(session) == 0
        count = session.scalar(select(func.count()).select_from(Equipment).where(Equipment.name.in_(names)))
        assert count == len(names)
