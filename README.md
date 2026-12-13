# Event Ticket Booking System

A general-admission ticket booking application with a FastAPI and PostgreSQL
backend and a React frontend. Customers can find events, book tickets, and
manage their own bookings. Administrators can manage events and capacity.

LIVE DEMO: https://event-ticket-booking-frontend-6ty7.onrender.com/?utm_source=chatgpt.com

## Problem statement and objectives

Finding events and reserving tickets should be straightforward, while event
capacity remains correct when multiple customers book at the same time. This
project provides an authenticated event catalogue and booking workflow, with
PostgreSQL transactions protecting seat inventory and preserving booking
history.

Project objectives:

- Apply a layered backend design with API routes, services, schemas, and
  SQLAlchemy models.
- Validate request data and enforce customer/admin permissions on the server.
- Use PostgreSQL and Alembic for persistent, versioned data.
- Prevent overselling and double cancellation under concurrent requests.
- Provide a responsive frontend that uses the real API.

## Features

### Customers

- Register an account and sign in with an access token.
- Browse upcoming published events and search by name, venue, category, date,
  and price.
- View event details, ticket price, and the derived remaining-seat count.
- Book a whole-number ticket quantity that does not exceed current availability.
- View their own bookings and cancel an eligible booking before the event starts.
- Retain cancelled bookings as historical records.

### Administrators

- Create, edit, and delete events, and add seats.
- Update event details, schedule, ticket price, and capacity.
- View draft events as well as published events.
- Delete an event only when it has no booking history. Capacity updates cannot
  reduce capacity below confirmed tickets.

The current backend also supports `DRAFT` and `PUBLISHED` event visibility.
Customers see published events; administrators can manage drafts. Booking
payments, refunds, and event cancellation are not implemented.

## Technology stack

| Area | Technologies |
| --- | --- |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| Database | PostgreSQL, SQLAlchemy 2.0, psycopg 3, Alembic |
| Authentication | PyJWT, pwdlib with Argon2 |
| Backend tests | Pytest, HTTPX, pytest-cov |
| Frontend | React, TypeScript, Vite, React Router, Axios, Tailwind CSS |
| Frontend tests and lint | Vitest, React Testing Library, jsdom, Oxlint |

Dependency versions are declared in [pyproject.toml](pyproject.toml) and
[frontend/package.json](frontend/package.json).

## Architecture and project structure

The browser application calls the FastAPI API using Axios and a Bearer access
token. API routes validate requests and delegate business rules to services.
Services use SQLAlchemy sessions to work with PostgreSQL. Alembic applies schema
migrations; the application does not create tables at startup.

```text
app/
  api/          FastAPI authentication, event, and booking routes
  core/         Settings, password hashing, and JWT functions
  db/           Declarative base, engine, and session dependency
  models/       User, Event, and Booking ORM models
  schemas/      Pydantic request and response schemas
  services/     Business logic, inventory, pagination, and transactions
alembic/
  versions/     Database migrations
tests/          Backend unit, API, and PostgreSQL integration tests
frontend/
  src/
    api/        Axios client and typed endpoint wrappers
    auth/       Authentication context and hook
    components/ Shared UI and route protection
    pages/      Login, registration, events, bookings, and admin pages
    types/      Frontend API types
```

## Database design

The initial Alembic migration creates three main entities:

- **User (`users`)** — UUID primary key, unique indexed normalized email,
  Argon2 password hash, `CUSTOMER` or `ADMIN` role, active flag, and
  timezone-aware creation/update timestamps.
- **Event (`events`)** — UUID primary key, unique indexed event code, name,
  optional description, venue name/address stored directly on the event,
  category, UTC-aware start/end timestamps, `NUMERIC(10, 2)` ticket price,
  positive `total_seats`, `DRAFT`/`PUBLISHED` status, and timestamps.
- **Booking (`bookings`)** — UUID primary key, user and event foreign keys,
  positive ticket quantity, unit-price and total-price snapshots,
  `CONFIRMED`/`CANCELLED` status, booking timestamp, and nullable cancellation
  timestamp.

A user has many bookings; an event has many bookings; each booking belongs to
one user and one event. Booking foreign keys use `ON DELETE RESTRICT`, preserving
booking history.

Remaining seats are derived as `total_seats - SUM(confirmed booking tickets)`;
there is no mutable available-seat counter. Booking, cancellation, and capacity
updates lock the event row before checking inventory. Cancellation also locks
the booking after the event, so the shared lock order is event then booking.
Database constraints enforce positive prices/capacities/ticket counts,
consistent cancellation timestamps, and valid event time order.

## API endpoints

All assessment endpoints use the `/api` prefix and JSON unless noted. Protected
endpoints require `Authorization: Bearer <access_token>`. `CUSTOMER` refers to
the customer/user role in the application; `ADMIN` is the administrator role.

| Method | Path | Access | Purpose and main request fields |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Health response: `{"status":"ok"}`. This route has no `/api` prefix. |
| `POST` | `/api/auth/register` | Public | Register with `email`, `password`; returns a safe user response, not a password/hash. |
| `POST` | `/api/auth/login` | Public | Verify `email` and `password`; returns `access_token` and `token_type`. |
| `GET` | `/api/auth/me` | Authenticated | Return the current safe user response. |
| `POST` | `/api/events` | ADMIN | Create an event. Fields include `event_code`, `name`, `venue_name`, `starts_at`, `ends_at`, `ticket_price`, `total_seats`; description, address, category, and status are optional. |
| `GET` | `/api/events` | Authenticated | List upcoming events. Supports `offset`, `limit`, category/search/name/venue, start-time and price filters, and `status` filtering for administrators. |
| `GET` | `/api/events/search` | Authenticated | Search upcoming events with `name`, `venue`, `category`, `date`, `min_price`, `max_price`, `offset`, and `limit`. |
| `GET` | `/api/events/{event_id}` | Authenticated | Retrieve event details, including exact `remaining_seats`. Customers can retrieve published events; administrators can also retrieve drafts. |
| `PUT`, `PATCH` | `/api/events/{event_id}` | ADMIN | Partially update event fields. The backend accepts both methods. |
| `POST` | `/api/events/{event_id}/add-seats` | ADMIN | Add capacity with `{"additional_seats": integer}`. |
| `DELETE` | `/api/events/{event_id}` | ADMIN | Delete an event only if it has no booking history. Returns `204` on success. |
| `POST` | `/api/events/{event_id}/book` | CUSTOMER | Book with `{"tickets": positive_integer}`. Booking is confirmed immediately and snapshots the event price. |
| `GET` | `/api/bookings/me` | Authenticated | List the signed-in user’s bookings. |
| `GET` | `/api/bookings` | Authenticated | Compatibility list endpoint; returns only the signed-in user’s bookings. |
| `GET` | `/api/bookings/{booking_id}` | Booking owner | Retrieve an individual booking. Administrators do not bypass owner checks. |
| `POST` | `/api/bookings/{booking_id}/cancel` | Booking owner | Cancel before the event starts. A booking can only be cancelled once. |

Additional implemented compatibility routes are `POST /api/bookings` with
`event_id` and `tickets`, and `PATCH /api/bookings/{booking_id}` with
`{"status":"CANCELLED"}`. The backend also mounts the authentication, event,
and booking routers at their unprefixed paths (for example, `/auth/login` and
`/events`). The event-specific booking route is mounted at
`/api/events/{event_id}/book`.

Common response codes include `401` for missing/invalid/expired authentication,
`403` for insufficient role or non-owner access, `404` for missing resources,
`409` for business conflicts, and `422` for invalid request data.

## Backend setup on Windows

### 1. Create and activate a virtual environment

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

If PowerShell blocks activation, use a process-scoped execution policy or call
the virtual environment interpreter directly. Do not change the machine-wide
execution policy just for this project.

### 2. Install backend dependencies

```powershell
python -m pip install -e ".[dev]"
```

### 3. Create PostgreSQL databases

Install/start PostgreSQL and use `psql` as a PostgreSQL administrator. Create
the application role and both databases; the test database is required for the
backend test suite:

```sql
CREATE ROLE event_booking_app LOGIN PASSWORD 'replace-with-a-local-password';
CREATE DATABASE event_ticket_booking OWNER event_booking_app;
CREATE DATABASE event_ticket_booking_test OWNER event_booking_app;
```

Use the same chosen local password in both database URLs below. URL-encode
reserved characters in a password used inside a URL. Never commit real
credentials.

### 4. Configure environment variables

Copy the example only if a local `.env` does not already exist, to avoid
overwriting local configuration:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set `APP_ENV=development`, `DATABASE_URL`, `TEST_DATABASE_URL`,
`JWT_SECRET`, and `JWT_ACCESS_TOKEN_MINUTES` in `.env`. Use the PostgreSQL
`psycopg` URL format shown in `.env.example`; use the exact test database name
`event_ticket_booking_test`. `JWT_SECRET` must be at least 32 characters. To
generate a local random value:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The settings select `DATABASE_URL` for development and `TEST_DATABASE_URL`
when `APP_ENV=test`. The test URL must point to a database different from the
development database and whose name ends in `_test`. The test suite also
asserts that the configured database is `event_ticket_booking_test`.

### 5. Apply Alembic migrations

With the virtual environment active and `.env` configured:

```powershell
alembic upgrade head
```

### 6. Start FastAPI

```powershell
python -m uvicorn app.main:app --reload
```

The backend is available at `http://127.0.0.1:8000`; its health endpoint is
`http://127.0.0.1:8000/health`. The frontend development proxy forwards `/api`
to `http://localhost:8000`.

## Frontend setup

Use Node.js 20.19+ or 22.12+ and npm. In PowerShell:

```powershell
Set-Location .\frontend
npm ci
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

The example sets `VITE_API_BASE_URL=/api`, which uses the Vite proxy. To use a
different API base URL, set `VITE_API_BASE_URL` in the local `.env.local`.
Cross-origin deployments need a same-origin reverse proxy or appropriate
backend CORS configuration; no deployment/CORS setup is included here.

## Running tests and validation

From the repository root, run backend tests against the configured PostgreSQL
test database:

```powershell
python -m pytest -v
```

The test `conftest.py` sets `APP_ENV=test` and a test JWT secret. Keep
`TEST_DATABASE_URL` pointed at the dedicated test database.

Run frontend tests, type-check/build, and lint:

```powershell
Set-Location .\frontend
npm test
npm run build
npm run lint
```

## Test results

Validation snapshot from **2026-12-13**:

- **Backend:** `python -m pytest -q` — **117 passed**. The suite includes
  configuration/schema/service tests, FastAPI authentication/event/booking
  tests, PostgreSQL connectivity and constraint checks, and concurrency tests.
  The concurrency tests use separate PostgreSQL sessions. The run emitted one
  third-party `DeprecationWarning` from Starlette for
  `anyio.abc.BlockingPortal`; it did not fail the suite.
- **Frontend:** `npm test` — **13 passed** across 4 Vitest files.
- **Frontend build:** `npm run build` — passed, including TypeScript checking.
- **Frontend lint:** `npm run lint` — passed.

The backend API tests use FastAPI’s `TestClient` and PostgreSQL test database;
they are automated API/database tests, not tests of a deployed service.
Separate from the automated suites, browser workflows were manually verified
against the local Vite app, FastAPI server, and test database: registration,
login, browse/search, event details, booking, owner cancellation and restored
seats, admin create/edit/add-seats/delete, authorization errors, validation
errors, and expired-token handling. These manual checks are not a committed
automated end-to-end test suite. No coverage percentage is claimed.

## Application Screenshots

### Login

![Login page](screenshots/login.png)

### Events

![Event listing](screenshots/events.png)

### Event Details

![Event details](screenshots/event-detail.png)

### My Bookings

![My bookings](screenshots/my-bookings.png)

### Admin Dashboard

![Admin dashboard](screenshots/admin-dashboard.png)

## Security and validation

- Passwords are hashed with Argon2; API responses omit password hashes.
- Access tokens are JWT Bearer tokens signed with HS256, using an
  environment-provided secret. The configured default lifetime is 30 minutes.
- The frontend stores the access token in tab-scoped `sessionStorage` and
  removes it on sign-out or an HTTP `401`. It does **not** use HTTP-only cookies.
- Backend role checks protect administrator operations. Booking access and
  cancellation are enforced by the backend and restricted to the booking owner.
- Pydantic validates request fields, including positive ticket quantities,
  decimal prices, and timezone-aware timestamps. Email addresses are normalized
  to lowercase.
- PostgreSQL constraints enforce important invariants. Booking, cancellation,
  and capacity updates use transactions and event-row locking to prevent
  overselling and duplicate seat restoration.
- The frontend’s protected routes improve navigation but are not a security
  boundary; the backend remains authoritative.

## My AI Usage

GitHub Copilot Agent in VS Code and ChatGPT assisted with requirement
clarification, architecture planning, implementation, test authoring, debugging,
integration checks, and documentation. Work was divided into small development
slices rather than generating the entire application at once.

AI-generated changes were checked against the actual backend routes and Pydantic
schemas, then validated with automated tests and manual browser workflows.
Those checks matter: generated code can assume the wrong field names, miss
authorization behavior, or appear correct without working against PostgreSQL.

This process reinforced the value of reading the existing implementation
before editing, writing focused tests, validating concurrency against the real
database, and distinguishing automated tests from manual checks. AI assistance
does not replace review: the session-storage token remains readable by
JavaScript, deployment CORS is not configured, and the manually verified
workflows are not yet automated end-to-end tests.

## Known limitations and future improvements

- Payment processing, automated refunds, event cancellation, ticket transfers,
  waiting lists, password reset, email verification, and account deletion are
  outside the current implementation.
- There is no self-service administrator registration or admin-provisioning
  workflow; registration creates a `CUSTOMER`.
- JWT access tokens are stored in `sessionStorage`, which is JavaScript-readable.
  An HTTP-only cookie approach would require a backend contract and CSRF design
  change.
- The admin dashboard lists upcoming events. Although the backend delete rule
  does not depend on an event’s date, past events are not currently surfaced in
  that dashboard list.
- No production deployment, reverse-proxy, or CORS configuration is included.
- Frontend browser workflows are manually verified but are not yet automated
  end-to-end tests. Audit logging remains a possible future enhancement.
