# GearBook

GearBook is an equipment booking application for browsing available equipment, viewing reservations, and creating or canceling bookings.

## Project status

The database, booking API, and web interface are implemented. The first release is undergoing final verification.

## Project structure

- `app/` - FastAPI application, database models, and demo data.
- `app/static/` - equipment booking interface.
- `migrations/` - Alembic database migrations.
- `tests/` - automated tests.

## Local setup

Install Python 3.12 and Docker with the Compose plugin. Create and activate a virtual environment, then run:

```sh
python -m pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait db
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --reload
```

The example environment contains local development credentials. PostgreSQL listens on the loopback interface. The demo catalog can be seeded again without creating duplicate items.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) to use GearBook. Select equipment, review its booking history, and create a reservation using local start and end times. Active bookings can be cancelled from the history.

The interactive OpenAPI documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Booking API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/equipment` | List equipment |
| GET | `/equipment/{equipment_id}/bookings` | View booking history |
| POST | `/bookings` | Create a booking |
| POST | `/bookings/{booking_id}/cancel` | Cancel a booking |

A booking request contains an equipment ID and two ISO 8601 timestamps with time-zone offsets.

```json
{
  "equipment_id": 1,
  "starts_at": "2030-01-01T10:00:00Z",
  "ends_at": "2030-01-01T11:00:00Z"
}
```

Reservations use half-open intervals `[start, end)`. The database returns a conflict through the API as HTTP 409 if an active booking overlaps the requested interval for the same equipment. Adjacent bookings, bookings for different items, and rebooking after cancellation are permitted. Cancellation keeps the booking in its history and is safe to repeat.

## Tests

Use a migrated test PostgreSQL database and set `DATABASE_URL` to its connection URL. The suite covers the API and the Chromium browser interface. Run:

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
```
