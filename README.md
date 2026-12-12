# OTT Content Aggregator API

A high-performance, asynchronous FastAPI backend serving a unified catalog of movies and shows across multiple OTT streaming platforms (Netflix, Hulu, Prime Video, Disney+, Max, etc.). Built with Clean Architecture, SQLAlchemy 2.0 (async PostgreSQL), Pydantic v2 strict validation, JWT authentication, Redis search caching with automatic write invalidation, FastAPI `BackgroundTasks` external catalog sync, and `pytest` + `httpx` automated testing.

---

## Technology Stack

- **Core Language**: Python 3.10+ (strict type hinting)
- **Web Framework**: FastAPI (async I/O + auto-generated OpenAPI/Swagger UI at `/docs`)
- **Database**: PostgreSQL + `asyncpg`
- **ORM & Migrations**: SQLAlchemy 2.0 (Async) + Alembic
- **Validation & Settings**: Pydantic v2 + `pydantic-settings`
- **Security**: JWT (`python-jose`) + bcrypt password hashing (`passlib`)
- **Caching**: Async Redis (`redis.asyncio`) with graceful fallback
- **Background Jobs & External HTTP**: FastAPI `BackgroundTasks` + `httpx.AsyncClient`
- **Testing**: `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `aiosqlite`

---

## Layered Architecture

```text
ott-content-aggregator-api/
├── alembic/                  # Async Alembic database migrations
│   └── versions/
├── src/
│   ├── core/                 # Configuration (settings.py), DB engine, JWT security, Redis cache
│   ├── models/               # SQLAlchemy 2.0 domain entities & M2M association tables
│   ├── schemas/              # Strict Pydantic v2 request/response DTOs
│   ├── services/             # Business logic (Auth, CatalogService, SyncService)
│   ├── api/
│   │   ├── dependencies.py   # FastAPI Depends (OAuth2 JWT current-user guard)
│   │   └── endpoints/        # FastAPI APIRouters (health, auth, genres, platforms, titles, sync)
│   └── main.py               # FastAPI app entrypoint & lifespan management
├── tests/                    # Pytest + httpx unit & integration test suite
├── .env.example              # Environment variable template
├── alembic.ini
├── pytest.ini
└── requirements.txt
```

| Directory | Architectural Layer | Responsibility |
| :--- | :--- | :--- |
| `src/core/` | Configuration & Infrastructure | Environment loading (`settings.py`), async DB engine (`database.py`), JWT/bcrypt utilities (`security.py`), async Redis client (`cache.py`). |
| `src/models/` | Domain Entities | SQLAlchemy 2.0 declarative models (`User`, `Title`, `Genre`, `Platform`) and many-to-many join tables (`title_genres`, `title_platforms`). |
| `src/schemas/` | Data Transfer Objects | Strict Pydantic v2 validation schemas for all incoming POST/PUT payloads and outgoing JSON responses. |
| `src/services/` | Business Logic | `CatalogService` (CRUD, optimized multi-filter search, cache invalidation), `auth_service`, and `sync_service`. |
| `src/api/` | Web Routing | Thin FastAPI `APIRouter` handlers extracting HTTP inputs, enforcing JWT `Depends`, delegating to services, and returning Pydantic models. |
| `tests/` | Quality Assurance | Async `pytest` + `httpx` tests covering security, auth, catalog CRUD, multi-filter search, Redis caching/invalidation, and background sync. |

---

## Local Setup & Installation

### 1. Clone & Create Virtual Environment

```bash
git clone https://github.com/sanaboyinasanthosh-hue/ott-content-aggregator-api.git
cd ott-content-aggregator-api

python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and set your PostgreSQL, JWT, and Redis credentials:

```bash
cp .env.example .env
```

```env
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/ott_content_db
SECRET_KEY=replace-with-a-strong-random-secret-key-at-least-32-chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REDIS_URL=redis://localhost:6379/0
CACHE_TTL_SECONDS=300
DEBUG=false
```

### 3. Run Database Migrations (Alembic)

Ensure PostgreSQL is running and the `ott_content_db` database exists, then apply all migrations:

```bash
alembic upgrade head
```

### 4. Start the API Server

```bash
uvicorn src.main:app --reload
```

- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON**: `http://127.0.0.1:8000/openapi.json`

---

## Key API Endpoints

### Health & Root
- `GET /` — API welcome & docs metadata
- `GET /health/` — Service liveness check
- `GET /health/database` — PostgreSQL async connectivity check

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Register a new user (bcrypt hashed password)
- `POST /api/v1/auth/login` — Verify credentials and receive a JWT Bearer token + user profile
- `POST /api/v1/auth/token` — OAuth2 password flow endpoint (powers Swagger UI **Authorize**)
- `GET /api/v1/auth/me` *(JWT Required)* — Return the authenticated user

### Catalog CRUD (`/api/v1/genres`, `/api/v1/platforms`, `/api/v1/titles`)
- `GET /api/v1/{resource}/` & `GET /api/v1/{resource}/{id}` — Read catalog entities (titles eagerly load `genres` and `platforms`)
- `POST`, `PUT`, `DELETE` *(JWT Required)* — Create, update, or delete entities; automatically invalidates Redis catalog search caches

### Advanced Search & Redis Caching
- `GET /api/v1/titles/search` — Filter simultaneously by `genre`, `genre_id`, `platform`, `platform_id`, `release_year`, `min_year`, `max_year`, `title_type`, `min_rating`, keyword `q`, `sort_by`, `sort_order`, `limit`, and `offset`. Returns `X-Cache: HIT|MISS`.
- `GET /api/v1/titles/popular` — Cached top-rated catalog queries (e.g., `?genre=Action&title_type=movie&limit=10`).

### Background OTT Catalog Sync (`/api/v1/sync`)
- `POST /api/v1/sync/catalog` *(JWT Required)* — Immediately returns `202 Accepted` with a `job_id` and executes an async `httpx` catalog fetch & idempotent DB upsert via FastAPI `BackgroundTasks`, invalidating Redis caches on completion.
- `GET /api/v1/sync/{job_id}` *(JWT Required)* — Poll sync job status and counts.

---

## Running Tests & Coverage

Tests run completely isolated against an async in-memory SQLite database and an async Redis stub (no external PostgreSQL/Redis required):

```bash
pytest --cov=src --cov-report=term-missing
```
