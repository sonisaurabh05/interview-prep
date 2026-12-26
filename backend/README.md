# Backend

FastAPI, SQLAlchemy and Alembic. `bash ../run_backend.sh` does all of this for you:

```bash
python3 -m venv venv && source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
python create_env.py          # creates .env with a random secret
alembic upgrade head          # creates or updates the database
uvicorn app.main:app --reload --port 8000
```

Run the tests with `python -m pytest`. They use a temporary SQLite database. To run them on PostgreSQL, set
`TEST_DATABASE_URL` to an **empty** database.

## Settings (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | required | Signs login tokens. At least 32 characters. |
| `ENVIRONMENT` | `development` | `production` turns off `/docs` |
| `DATABASE_URL` | `backend/interview_prep.db` | For PostgreSQL, install `requirements-postgres.txt` and use `postgresql+psycopg://...` |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed browser origins, comma-separated |
| `UPLOAD_DIR` | `backend/uploads` | Resumes and recordings |
| `MAX_RESUME_MB`, `MAX_AUDIO_MB` | `5`, `15` | Upload limits |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | `30`, `30` | Token lifetimes. The web app renews the access token by itself. |
| `RATE_LIMIT_ENABLED` | `true` | Per address and minute: 10 sign-ins, 10 sign-ups, 10 password checks, 20 resume uploads. Counted per process. |
| `CLIENT_IP_HEADER` | empty | Header in which the host puts the visitor's address, for the limits above. Use only one the host always overwrites. |
| `LOG_LEVEL`, `LOG_JSON` | `INFO`, `false` | Logging |
| `AI_...` | | See [AI](#ai) |

## API

Everything is under `/api/v1`. Send `Authorization: Bearer <access_token>` except where marked public.
Errors look like `{"error": "message", "fields": {...}}`. Full schemas are at `/docs`.

| Endpoint | Purpose |
|---|---|
| `POST /auth/signup`, `/auth/login` | Public. Returns tokens. |
| `POST /auth/refresh` | New access token. Send the refresh token. |
| `POST /auth/logout`, `GET /auth/me` | Sign out one device, current user |
| `POST /auth/logout-all` | Revokes every token of the user, on every device |
| `POST /auth/oauth` | Returns 501: not configured |
| `GET, PATCH /users/me` | Profile. A new email also needs `current_password`. |
| `POST /users/me/password` | Change password. Revokes all older tokens and returns new ones. |
| `GET, PATCH /users/me/settings` | Preferences |
| `GET /catalog` | Public. Roles and interview options. |
| `GET /questions` | Browse the question bank |
| `POST, GET /interviews` | Create, list. `mode` is `bank` (default) or `ai`. |
| `GET, DELETE /interviews/{id}` | One interview |
| `PUT /interviews/{id}/questions/{qid}/answer` | Save an answer. Empty means skipped. |
| `PUT, GET, DELETE /interviews/{id}/questions/{qid}/audio` | Recording: WebM, Ogg or MP4, checked by content |
| `POST /interviews/{id}/questions/{qid}/submit` | AI interviews: save the answer, evaluate it and get the next question |
| `POST /interviews/{id}/questions/{qid}/evaluate` | AI interviews: evaluate again after a failure |
| `POST /interviews/{id}/report` | AI interviews: write the report again after a failure |
| `POST /interviews/{id}/complete` | Finish and evaluate |
| `GET /ai/usage` | Your AI requests, tokens and estimated cost |
| `POST /analyses` | Upload a resume |
| `POST /analyses/{id}/assessment` | AI assessment, with an optional `job_description` |
| `GET /analyses`, `GET, DELETE /analyses/{id}` | List, show, delete |
| `GET /analyses/{id}/skill-gap`, `/plan`, `/report` | Skills, 7-day plan, PDF |
| `PATCH /analyses/{id}/plan-progress` | Tick off plan days |
| `GET /dashboard`, `GET /progress` | Statistics |
| `GET /health` | Public |

Routes are plain functions rather than `async`, because the database driver and file parsing block.
FastAPI runs them in a thread pool, which keeps the server responsive.

Code that reads a row and then changes it must load it with `get_owned(..., lock=True)`, so that simultaneous
requests cannot overwrite each other. Resumes are parsed in a separate process that is stopped after 20 seconds.

## Database

Tables: `users`, `user_settings`, `analyses`, `interview_sessions`, `interview_questions`, `ai_calls`.

```bash
alembic upgrade head                              # apply migrations
alembic revision --autogenerate -m "description"  # after changing a model
```

Copy `interview_prep.db` before upgrading a database you care about.

## AI

`app/services/ai/client.py` is the only way to a model. Its `generate` applies the limits, asks for JSON in a fixed
schema, checks the reply, retries when that can help, and records tokens and estimated cost in `ai_calls`.
A failed request leaves the answer marked "failed" with a reason and no score, and the user can try again.

| Variable | Default | Purpose |
|---|---|---|
| `AI_PROVIDER` | `gemini` in `.env.example` | `none` switches AI off |
| `GEMINI_API_KEY` | empty | AI stays off until this is set |
| `AI_FREE_TIER_ONLY` | `true` | Refuses every model not on the free list, including all of OpenAI and Claude |
| `AI_MODEL` | `gemini-3.5-flash-lite` | Also free: `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.1-flash-lite`. The 3.8 and 3.6 models timed out in our tests on the free tier. |
| `AI_REASONING` | `medium` | `low` is a little faster but judged less carefully in our tests. `high` is slower. |
| `AI_TIMEOUT_SECONDS`, `AI_MAX_RETRIES` | `45`, `2` | Per request |
| `AI_MAX_OUTPUT_TOKENS` | `4096` | Per reply, including reasoning. Too low a value cuts replies off. |
| `AI_MAX_INPUT_CHARS` | `24000` | Longest resume text sent |
| `AI_DAILY_CALLS_PER_USER` | `100` | Requests per user in 24 hours |
| `AI_MAX_CONCURRENT` | `8` | Requests at the same time, for the whole server. Each user may have two. |
| `AI_DAILY_BUDGET_USD` | `1.0` | Whole server. Only applies when `AI_FREE_TIER_ONLY=false`. |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | empty | For the inactive providers below |
| `AI_BASE_URL` | empty | Address of a gateway or proxy to use instead of the provider's own |
| `AI_INPUT_PRICE`, `AI_OUTPUT_PRICE` | empty | Set both to estimate the cost of a model that `pricing.py` does not list |

**Free tier.** Google's [pricing page](https://ai.google.dev/gemini-api/docs/pricing) listed those four models as free of
charge on 2026-12-26. `AI_FREE_TIER_ONLY` limits the choice of model, but only Google knows whether your project is
billed: use a key from a project without billing. Limits are per project, and yours are shown in
[AI Studio](https://aistudio.google.com/rate-limit). For Flash-Lite we saw 15 requests a minute, shared by all users of the
server: about three or four people interviewing at once. The daily limit resets at midnight Pacific time. When it is used up,
the app says so and stops sending requests for up to an hour at a time.

**Requests.** An interview of N questions takes N + 2: one to start, one per answer (it evaluates the answer and asks the
next question together) and one for the report. A resume assessment takes one. Retries come on top.

**Privacy.** Questions, answers and resume text go to the provider. Email addresses, phone numbers and links are removed
from resumes first. Names and employers are not.

**OpenAI and Claude** are written and tested against simulated replies, but switched off and never tried for real. They
cost money. To use one, set `AI_PROVIDER`, its key and `AI_FREE_TIER_ONLY=false`, and check the prices in `pricing.py`.

**Another provider** needs a class with `complete()` in `providers.py`, an entry in `factory.py` and prices in `pricing.py`.
Tests replace the network with scripted replies, so they need no key and cost nothing.
