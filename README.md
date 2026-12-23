# GearBook

GearBook is an equipment booking application for browsing available equipment, viewing reservations, and creating or canceling bookings.

## Project status

The database foundation is in place. The booking API and user interface are planned.

## Project structure

- `app/` - application code and database models.
- `migrations/` - Alembic database migrations.
- `tests/` - automated tests.

## Database setup

Install Python 3.12 and Docker with the Compose plugin. Create and activate a virtual environment, then run:

```sh
python -m pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait db
python -m alembic upgrade head
```

The example environment contains local development credentials. PostgreSQL listens on the loopback interface.

## Booking data

Bookings reference one equipment item and store start and end times with time-zone information. Reservations use half-open intervals `[start, end)`. The database rejects overlapping active bookings for the same equipment and permits adjacent bookings, bookings for different items, and rebooking after cancellation.

## Database tests

Use a migrated test PostgreSQL database and set `DATABASE_URL` to its connection URL. Run:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```
