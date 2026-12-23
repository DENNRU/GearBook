from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import create_database_engine
from app.models import Equipment


DEMO_EQUIPMENT = (
    ("Cinema camera", "4K video camera with a standard zoom lens."),
    ("Portable projector", "Compact projector for presentations and screenings."),
    ("Carbon fibre tripod", "Lightweight tripod with a fluid video head."),
    ("Wireless microphone kit", "Two transmitters and a portable receiver."),
    ("LED lighting kit", "Two adjustable LED panels with stands and power supplies."),
)


def seed_equipment(session: Session) -> int:
    session.execute(text("LOCK TABLE equipment IN SHARE ROW EXCLUSIVE MODE"))
    existing_names = set(session.scalars(select(Equipment.name)))
    items = [
        Equipment(name=name, description=description)
        for name, description in DEMO_EQUIPMENT
        if name not in existing_names
    ]
    session.add_all(items)
    return len(items)


def main() -> None:
    engine = create_database_engine()
    try:
        with Session(engine) as session, session.begin():
            added = seed_equipment(session)
        print(f"Added {added} demo equipment items.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
