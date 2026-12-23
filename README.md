# GearBook

GearBook is an equipment booking application for browsing equipment, viewing reservations, and creating or canceling bookings.

The first version is ready for local use as a single-user demo. PostgreSQL prevents overlapping reservations for the same equipment, including reservations submitted concurrently.

## Technology

- FastAPI, Pydantic, and SQLAlchemy on Python 3.12.
- PostgreSQL 17 with Alembic migrations and Docker Compose.
- A responsive HTML, CSS, and JavaScript interface served by the application.

## Getting started

Install Python 3.12 and Docker with the Compose plugin. Ensure Python is available on your PATH. On Windows, start Docker Desktop before running Compose commands.

Clone the repository and enter the project directory:

```sh
git clone https://github.com/DENNRU/GearBook.git
cd GearBook
```

### Windows (PowerShell)

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### macOS and Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait db
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --reload
```

These initial setup commands create an environment from `.env.example`, apply the migrations, and seed five fictional equipment items. Keep the existing `.env` on subsequent launches. The sample credentials are intended for local development and PostgreSQL listens on the loopback interface.

## Using GearBook

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

1. Select an equipment item from the catalog and review its booking history.
2. Choose a start and end time in your browser's local time zone.
3. Click **Create booking**. A conflicting reservation displays an error and the existing reservation stays in the history.
4. Click **Cancel booking** to release an active reservation. The cancelled booking stays visible in the history.

The interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

To stop GearBook, press `Ctrl+C` in the application terminal, then run `docker compose down`. The named PostgreSQL volume preserves equipment and booking data. To start again, run `docker compose up -d --wait db` and the Uvicorn command for your platform.

## Booking API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/equipment` | List equipment |
| GET | `/equipment/{equipment_id}/bookings` | View booking history |
| POST | `/bookings` | Create a booking |
| POST | `/bookings/{booking_id}/cancel` | Cancel a booking |

A booking request contains an equipment ID from the catalog and two ISO 8601 timestamps with time-zone offsets.

```json
{
  "equipment_id": 1,
  "starts_at": "2030-01-01T10:00:00Z",
  "ends_at": "2030-01-01T11:00:00Z"
}
```

Reservations use half-open intervals `[start, end)`. PostgreSQL stores the timestamps with time-zone information and uses a GiST exclusion constraint to prevent intersecting active reservations for the same item. Each creation transaction locks the selected equipment row to serialize competing inserts for that item. Successful creation returns HTTP 201 and a conflict returns HTTP 409. Adjacent reservations, reservations for separate items, and rebooking after cancellation are permitted. Repeating a cancellation returns the same cancelled booking.

## Tests

Run the tests against a separate PostgreSQL database to keep their records isolated from the demo. With the default local credentials, start Compose and create the test database once:

```sh
docker compose up -d --wait db
docker compose exec -T db createdb -U gearbook gearbook_test
```

In a separate PowerShell terminal in the project directory:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://gearbook:gearbook@localhost:5432/gearbook_test"
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS or Linux:

```sh
source .venv/bin/activate
export DATABASE_URL="postgresql+psycopg://gearbook:gearbook@localhost:5432/gearbook_test"
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m alembic upgrade head
python -m pytest -q
```

The suite covers database constraints, validation, concurrent HTTP requests, the equipment seed, and end-to-end booking in Chromium. GitHub Actions verifies the clean Compose startup, the Uvicorn entry point, migration rollback and reapplication, and the complete test suite.

## Project structure

- `app/` - FastAPI application, database models, and demo catalog.
- `app/static/` - web interface.
- `migrations/` - Alembic database migrations.
- `tests/` - database, API, and browser tests.
