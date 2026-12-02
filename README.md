# AI Smart Gateway

> **Live Deployment (Render):** https://ai-smart-gateway-q2fn.onrender.com  
> **Gateway Key (`GATEWAY_KEY` / `GATEWAY_API_KEY`):** `[rkEy7NWcJFPW9nNv0EGZbzazI5TFNQCG024tpS8HAps]` *(Required via the `X-API-Key` header or Web UI for `/v1/logs`, `/v1/usage`, and `/v1/usage/{request_id}`; `POST /v1/chat` is public)*

---

**AI Smart Gateway** is a FastAPI-based LLM API gateway and observability dashboard built on top of the **Groq** inference API (`openai/gpt-oss-20b`). It sits in front of the AI provider to provide public chat access with per-IP rate limiting, in-memory response caching, exponential-backoff retries, token/cost estimation, SQLite request logging, structured JSON logs, API-key-protected usage/log endpoints, and a built-in web UI.

---

## Table of Contents

- [Features](#features)
- [Architecture & Request Flow](#architecture--request-flow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Environment Variables](#environment-variables)
- [Local Setup & Running](#local-setup--running)
- [Deploying on Render](#deploying-on-render)
- [API Reference](#api-reference)
- [Built-in Web Dashboard](#built-in-web-dashboard)
- [Database & Cost Calculation](#database--cost-calculation)

---

## Features

- **Scoped API Key Authentication (`X-API-Key`)**: Constant-time verification (`secrets.compare_digest`) against `GATEWAY_API_KEY` protects observability endpoints (`/v1/logs`, `/v1/usage`, `/v1/usage/{request_id}`), while keeping `POST /v1/chat`, health checks, interactive API docs, and the web UI publicly accessible.
- **Rate Limiting**: In-memory per-client-IP sliding-window rate limiter (`RATE_LIMIT` requests per `RATE_LIMIT_WINDOW` seconds) returning `429 Too Many Requests` when exceeded.
- **In-Memory TTL Caching**: Case-insensitive, whitespace-trimmed prompt caching (`CACHE_TTL` seconds). Cache hits return immediately with `0` tokens and `$0.0` estimated cost.
- **Resilient Groq Integration**: Uses the official `groq` Python SDK with configurable request timeout (`AI_TIMEOUT`) and custom exponential backoff retries (`2 ** attempt` seconds up to `RETRY_COUNT`) on `APIConnectionError`, `RateLimitError`, and `InternalServerError`.
- **Token Usage & Cost Estimation**: Tracks `prompt_tokens`, `completion_tokens`, and `total_tokens` per request and estimates USD cost using configured per-million-token pricing.
- **SQLite Persistence**: Automatically initializes `gateway.db` (`request_logs` table) on startup with non-destructive column migration checks, storing every successful and failed request.
- **Structured JSON Logging**: Emits JSON-formatted logs to stdout via `python-json-logger` including `request_id`, `latency_ms`, `status`, `cache` (`hit`/`miss`), token counts, and `estimated_cost`.
- **Request Tracing**: Assigns a unique UUID (`X-Request-ID` header) to every HTTP request and response.
- **Built-in Web UI**: Dark-themed single-page dashboard served directly at `/` and `/ui` for public chat testing, health monitoring, and key-protected usage metrics, log filtering, and per-request inspection.

---

## Architecture & Request Flow

```text
Client / Web UI
   │
   ▼
[1] Request ID Middleware      ──► Generates UUID, sets request.state.request_id & X-Request-ID header
   │
   ▼
[2] Authentication Middleware  ──► Public: /, /ui, /health, /health/ai, /docs, /redoc, /openapi.json, /v1/chat
   │                               Protected (X-API-Key): /v1/logs, /v1/usage, /v1/usage/{request_id} (401 on failure)
   ▼
[3] Rate Limit Middleware      ──► Sliding window per client IP (429 on limit exceeded)
   │
   ▼
Route Handler (POST /v1/chat)
   ├──► Cache Hit  ──► Returns cached reply (0 tokens, $0.0 cost)
   └──► Cache Miss ──► Groq API (retry_request + timeout) ──► Calculate cost ──► Store in cache
   │
   ▼
SQLite (gateway.db) + Structured JSON Log ──► JSON ChatResponse
```

---

## Tech Stack

- **Web Framework:** FastAPI
- **ASGI Server:** Uvicorn
- **AI Provider SDK:** Groq (`openai/gpt-oss-20b`)
- **HTTP Client:** HTTPX
- **Configuration:** `python-dotenv`
- **Logging:** `python-json-logger`
- **Database:** SQLite (`sqlite3`, stored in `gateway.db`)
- **Frontend:** Vanilla HTML, CSS, and JavaScript (`static/index.html`)

---

## Project Structure

```text
ai-smart-gateway/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app, Pydantic schemas, routes, HTTP middlewares
│   ├── config.py                # Environment variable loading & startup validation
│   ├── database.py              # SQLite initialization, migrations, and query helpers
│   ├── logging_config.py        # Structured JSON stdout logger setup
│   ├── security.py              # Constant-time X-API-Key verification
│   ├── middleware/
│   │   └── rate_limiter.py      # In-memory per-IP sliding-window rate limiter
│   └── services/
│       ├── __init__.py
│       ├── cache.py             # In-memory TTL response cache
│       ├── cost_calculator.py   # Prompt/completion token cost calculation
│       ├── groq_service.py      # Groq client, chat completion & provider health check
│       ├── llm.py               # (Placeholder file)
│       └── retry_handler.py     # Exponential backoff retry wrapper
├── static/
│   └── index.html               # Built-in Web UI dashboard (served at / and /ui)
├── tests/
│   └── test_api.py              # (Placeholder test file)
├── requirements.txt             # Python dependencies
├── .gitignore
└── README.md
```

---

## Environment Variables

Environment variables are loaded from `.env` (via `python-dotenv`) and validated at startup in `app/config.py`. The application will fail fast with a `ValueError` if required keys are missing or numeric bounds are invalid.

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | — | Your Groq API key used by the Groq SDK. |
| `GATEWAY_API_KEY` | **Yes** | — | Secret key clients must send in the `X-API-Key` header for `/v1/logs` and `/v1/usage*`. |
| `APP_NAME` | No | `AI Smart Gateway` | Display name returned by `/health` and shown in the UI. |
| `APP_ENV` | No | `development` | Environment name (e.g., `development`, `production`). |
| `RATE_LIMIT` | No | `10` | Max requests allowed per IP within `RATE_LIMIT_WINDOW` (`> 0`). |
| `RATE_LIMIT_WINDOW` | No | `60` | Sliding window duration in seconds (`> 0`). |
| `CACHE_TTL` | No | `300` | In-memory cache entry lifetime in seconds (`> 0`). |
| `MAX_MESSAGE_LENGTH` | No | `4000` | Maximum allowed prompt length for `/v1/chat` (`> 0`). |
| `AI_TIMEOUT` | No | `15` | Timeout in seconds for Groq API calls (`> 0`). |
| `RETRY_COUNT` | No | `3` | Number of retries on transient Groq errors (`>= 0`). |

Example `.env` file:

```env
GROQ_API_KEY=gsk_your_groq_api_key
GATEWAY_API_KEY=your_gateway_secret_key
APP_NAME=AI Smart Gateway
APP_ENV=development
RATE_LIMIT=10
RATE_LIMIT_WINDOW=60
CACHE_TTL=300
MAX_MESSAGE_LENGTH=4000
AI_TIMEOUT=15
RETRY_COUNT=3
```

---

## Local Setup & Running

1. **Clone the repository**

   ```bash
   git clone https://github.com/AejazAhammad/AI-Smart-Gateway.git
   cd AI-Smart-Gateway
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Create a `.env` file in the project root with at least `GROQ_API_KEY` and `GATEWAY_API_KEY`.

5. **Start the server**

   ```bash
   uvicorn app.main:app --reload
   ```

6. **Access the app**

   - Web Dashboard: `http://127.0.0.1:8000/` (or `/ui`)
   - Swagger UI: `http://127.0.0.1:8000/docs`
   - ReDoc: `http://127.0.0.1:8000/redoc`

---

## Deploying on Render

Live instance: **https://ai-smart-gateway-q2fn.onrender.com**

Render **Web Service** configuration:

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables:** Set `GROQ_API_KEY`, `GATEWAY_API_KEY`, and optionally `APP_ENV=production` in the Render dashboard.
- **Health Check Path:** `/health`

> **Note:** On Render's ephemeral filesystem (without a persistent disk), `gateway.db`, the in-memory response cache, and rate-limit counters reset on service restarts or redeployments.

---

## API Reference

Every response includes an `X-Request-ID` header.

### Public Endpoints (No `X-API-Key` Required)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the built-in Web UI (`static/index.html`). |
| `GET` | `/ui` | Alias for the built-in Web UI. |
| `GET` | `/health` | Returns gateway status, `app_name`, `environment`, and UTC `timestamp`. |
| `GET` | `/health/ai` | Verifies Groq connectivity via `client.models.list()`. Returns `200` if healthy or `503` if unavailable. |
| `GET` | `/docs` / `/redoc` | Interactive OpenAPI documentation. |
| `POST` | `/v1/chat` | Sends a prompt to the gateway (rate-limited, cached, and logged). |

#### `POST /v1/chat`

Trims whitespace and validates length (`1` to `MAX_MESSAGE_LENGTH`). Does **not** require `X-API-Key`.

**Request:**

```bash
curl -X POST "https://ai-smart-gateway-q2fn.onrender.com/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain API gateways in two sentences."}'
```

**Response (`200 OK`):**

```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "reply": "...",
  "latency_ms": 412.35,
  "prompt_tokens": 18,
  "completion_tokens": 42,
  "total_tokens": 60,
  "estimated_cost": 0.00001395
}
```

---

### Protected Endpoints (`X-API-Key` Required)

The following observability and telemetry endpoints require the `X-API-Key` header matching `GATEWAY_API_KEY`:

#### `GET /v1/usage`

Returns aggregated metrics across all logged requests:

```bash
curl "https://ai-smart-gateway-q2fn.onrender.com/v1/usage" \
  -H "X-API-Key: YOUR_GATEWAY_API_KEY"
```

```json
{
  "total_requests": 12,
  "successful_requests": 11,
  "failed_requests": 1,
  "prompt_tokens": 240,
  "completion_tokens": 680,
  "total_tokens": 920,
  "estimated_cost": 0.000222
}
```

#### `GET /v1/usage/{request_id}`

Returns usage and timing details (`request_id`, `status`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost`, `created_at`) for a single request, or `404` if not found.

#### `GET /v1/logs`

Returns recent rows from `request_logs` ordered by `created_at DESC`.

- Query parameters:
  - `limit`: integer between `1` and `100` (default `20`)
  - `status`: optional filter (`success` or `error`)

---

### Error Codes

| Status | Meaning |
| :--- | :--- |
| `400` | Invalid query parameter on `/v1/logs` (`limit` out of range or invalid `status`). |
| `401` | Missing or invalid `X-API-Key` header on protected endpoints (`/v1/logs`, `/v1/usage`, `/v1/usage/{request_id}`). |
| `404` | `request_id` not found on `/v1/usage/{request_id}`. |
| `422` | Empty/whitespace-only or overly long `message` in `POST /v1/chat`. |
| `429` | Per-IP rate limit exceeded. |
| `502` | Upstream Groq AI provider request failed after retries. |
| `503` | Groq AI provider unreachable during `/health/ai`. |

---

## Built-in Web Dashboard

Opening `/` or `/ui` (e.g., https://ai-smart-gateway-q2fn.onrender.com) loads `static/index.html`, which provides:

1. **Header Status & Auth Bar:** Live badges for Gateway (`/health`) and AI Provider (`/health/ai`), plus a `GATEWAY_API_KEY` input (stored in browser `sessionStorage`) to unlock Usage and Logs.
2. **Chat Panel (`POST /v1/chat`):** Public prompt console (`Ctrl+Enter` / `Cmd+Enter` shortcut, 4000-character counter) displaying replies with request ID, latency, token breakdown, estimated cost, and cache-hit indicators—works without entering an API key.
3. **Usage Summary & Lookup (`GET /v1/usage`, `GET /v1/usage/{request_id}`):** Protected live counters for total/successful/failed requests, token totals, estimated spend, and a request ID inspector.
4. **Recent Request Logs (`GET /v1/logs`):** Protected, filterable table by status (`success`/`error`) and row limit (`10`/`20`/`50`/`100`); clicking any `request_id` populates the Lookup panel.

---

## Database & Cost Calculation

- **SQLite (`gateway.db`)**: Stores requests in the `request_logs` table with columns `request_id`, `message`, `latency_ms`, `status`, `created_at`, `prompt_tokens`, `completion_tokens`, `total_tokens`, and `estimated_cost`.
- **Cost Formula (`app/services/cost_calculator.py`)**:
  - Input rate: `$0.075` per 1,000,000 prompt tokens
  - Output rate: `$0.30` per 1,000,000 completion tokens
  - Rounded to 10 decimal places (`0.0` on cache hits).