# GearBook

A web application for booking shared equipment, built with FastAPI and PostgreSQL. Browse equipment, create reservations, view booking history, and cancel bookings through a responsive web interface.

GearBook is a local single-user demo focused on reliable reservations and database-level concurrency control.

## Features

- Equipment catalog with five fictional demo items.
- Booking creation and cancellation with time-zone-aware timestamps.
- Conflict detection for overlapping active reservations, including concurrent requests.
- Interactive OpenAPI documentation and automated database, API, and browser tests.

## Quick start

Requires Python 3.12 and Docker with the Compose plugin. On Windows, start Docker Desktop first.

```sh
git clone https://github.com/DENNRU/GearBook.git
cd GearBook
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**macOS / Linux**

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

Open [GearBook](http://127.0.0.1:8000) or [Swagger UI](http://127.0.0.1:8000/docs). Select equipment, choose a time interval, and create or cancel a reservation. The seed command can be run repeatedly.

For subsequent launches, keep your existing `.env`, start the database, and run Uvicorn. To stop the app, press `Ctrl+C` and run `docker compose down`. The named PostgreSQL volume preserves your data.

## Architecture

The browser communicates with a FastAPI backend over HTTP. FastAPI serves the HTML, CSS, and vanilla JavaScript interface and uses Pydantic for request validation. SQLAlchemy manages database sessions and models, Psycopg connects to PostgreSQL 17, and Alembic manages schema migrations. Docker Compose provides the local database.

| Path | Responsibility |
| --- | --- |
| `app/main.py` | HTTP endpoints and application lifecycle |
| `app/schemas.py` | Request validation and response schemas |
| `app/models.py`, `app/database.py` | Database models and sessions |
| `app/static/` | Web interface |
| `migrations/` | Alembic migrations |
| `tests/` | Database, API, and browser tests |

Bookings use half-open time intervals `[start, end)`. PostgreSQL enforces an exclusion constraint on active reservations. Creation transactions lock the selected equipment row to serialize competing inserts. A successful booking returns HTTP 201 and an overlapping booking returns HTTP 409. Adjacent reservations and rebooking after cancellation are allowed.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/equipment` | List equipment |
| GET | `/equipment/{equipment_id}/bookings` | View booking history |
| POST | `/bookings` | Create a booking |
| POST | `/bookings/{booking_id}/cancel` | Cancel a booking |

## Tests

With the default local credentials, create a dedicated test database once:

```sh
docker compose exec -T db createdb -U gearbook gearbook_test
```

Set `DATABASE_URL` to `postgresql+psycopg://gearbook:gearbook@localhost:5432/gearbook_test` in a separate terminal (`$env:DATABASE_URL` in PowerShell, `export DATABASE_URL` in Bash). Use your virtual environment's Python for the following commands:

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m alembic upgrade head
python -m pytest -q
```

GitHub Actions verifies clean startup, migration rollback and reapplication, concurrent booking requests, browser workflows, and persistence across Compose restarts.
