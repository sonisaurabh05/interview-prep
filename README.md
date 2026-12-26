# Interview Prep

A full-stack interview practice app. An AI interviewer asks questions for your role, reads each answer, follows up on weak
points and writes a report. It also checks your resume against a role or job description.

**React · FastAPI · PostgreSQL / SQLite · Google Gemini · Docker**

**Live demo: https://interview-prep-saurabh.vercel.app**. It runs on free hosting, so the first visit can take about a minute.
Please don't enter private details: on Gemini's free tier, Google may use what you send.

![Report after an AI interview](docs/screenshots/report.png)

It is honest about its scores: every result says whether AI or fixed rules produced it, and a failed AI request never turns
into a made-up score. All features except the AI ones work without a key.

## Features

| Feature | Scored by |
|---|---|
| **AI interviews**: one question at a time, follow-ups, changing difficulty and a final report | AI |
| **AI feedback**: accuracy, understanding, relevance, clarity, communication, structure, and a stronger answer | AI |
| **AI resume assessment**: role match, skills with quotes from the resume, gaps and improvements | AI |
| **Question bank interviews**: 103 questions for nine roles and five interview types | Fixed rules |
| **Resume check**: skills by keyword, ATS and structure checks, a 7-day plan and a PDF report | Fixed rules |
| **Progress**: trends, strong and weak topics, suggestions | Averages, AI and rules kept apart |
| **Voice**: record and replay answers, hear questions read aloud. Not transcribed or scored. | – |

## Screenshots

| | |
|---|---|
| ![Setting up an interview](docs/screenshots/setup.png) Setting up an interview | ![Answering a question](docs/screenshots/interview.png) Answering a question |
| ![Feedback on one answer](docs/screenshots/feedback.png) Feedback on one answer | ![AI resume assessment](docs/screenshots/resume.png) AI resume assessment |
| ![Dashboard](docs/screenshots/dashboard.png) Dashboard | <img src="docs/screenshots/mobile.png" alt="Report on a phone" width="220"> Report on a phone |

The feedback shown is real Gemini output. The people and answers are invented.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | React 18, React Router 7, Tailwind CSS 3, Vite 8 |
| Backend | Python 3.11+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 17 in Docker, SQLite for local development |
| AI | Google Gemini (`gemini-3.5-flash-lite`) with structured JSON output |
| Security | bcrypt, JWT access and refresh tokens, rate limits, content security policy |
| Tests | pytest, Vitest, ESLint |

## System architecture

```mermaid
flowchart LR
    user(["Browser<br/>React web app"])

    subgraph server["Your server"]
        proxy["HTTPS proxy<br/>(production)"]
        web["Web container<br/>nginx: static files, security headers"]
        subgraph api["API container: FastAPI"]
            routes["Routes /api/v1<br/>sign-in, limits, validation"]
            rules["Rule-based services<br/>question bank, resume checks, progress"]
            aisvc["AI services<br/>interviews, resume assessment"]
            client["AI client<br/>quota, retries, JSON checks, usage"]
            parser["Resume parser<br/>separate process, time limit"]
        end
        db[("PostgreSQL<br/>or SQLite in development")]
        files[("Uploads volume<br/>resumes, recordings")]
    end

    gemini["Google Gemini API"]

    user -->|HTTPS| proxy --> web
    web -->|/api| routes
    routes --> rules
    routes --> aisvc
    rules --> parser
    aisvc --> parser
    aisvc --> client
    client -->|"key stays on the server"| gemini
    rules --> db
    aisvc --> db
    client --> db
    rules --> files
    parser --> files
```

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows how one answer is evaluated, the data model and the main decisions.

## Installation

You need Python 3.11+ and Node.js 22.12+.

| | macOS / Linux | Windows |
|---|---|---|
| Both together | `bash run_both.sh` | Run the two scripts below in separate terminals |
| API only | `bash run_backend.sh` | `run_backend.bat` |
| Web app only | `bash run_frontend.sh` | `run_frontend.bat` |

Open http://localhost:5173. The scripts install dependencies, create `backend/.env` with a random secret, and update the
database.

With Docker instead, including PostgreSQL: see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#1-try-it-on-your-computer).

### Switch on AI

1. Create a key at https://aistudio.google.com/apikey, in a Google project **without billing**. Then nothing can be charged.
2. Put it in `backend/.env` as `GEMINI_API_KEY=...`. Never put it in the frontend or commit it.
3. In `backend`, run `venv/bin/python check_ai.py` (Windows: `venv\Scripts\python check_ai.py`). It makes one small request.
4. Restart the app.

On the free tier, Google limits how much you can use each day and **may use what you send to improve its products**.
The app tells users this before they send anything. See [backend/README.md](backend/README.md#ai) for models and limits.

## Environment variables

The most important ones, in `backend/.env`. [backend/README.md](backend/README.md#settings-env) lists them all.

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | created by the scripts | Signs login tokens. At least 32 characters. |
| `GEMINI_API_KEY` | empty | AI features are off until this is set |
| `AI_PROVIDER` | `gemini` in the created file | `none`, or leaving it out, switches AI off |
| `AI_FREE_TIER_ONLY` | `true` | Refuses models that are not on the free list |
| `AI_DAILY_CALLS_PER_USER` | `100` | AI requests per user in 24 hours |
| `DATABASE_URL` | local SQLite file | `postgresql+psycopg://...` for PostgreSQL |
| `CORS_ORIGINS` | `http://localhost:5173` | Web addresses allowed to call the API |
| `ENVIRONMENT` | `development` | `production` turns off `/docs` |

`.env` files, databases and uploads are excluded from Git and from the Docker images.

## API documentation

With the app running in development, http://localhost:8000/docs lists every endpoint and lets you try it. The main ones,
under `/api/v1`:

| Endpoint | Purpose |
|---|---|
| `POST /auth/signup`, `/auth/login`, `/auth/refresh` | Accounts and tokens |
| `POST /interviews` | Start an interview, with `mode` `ai` or `bank` |
| `POST /interviews/{id}/questions/{qid}/submit` | AI interview: evaluate an answer and get the next question |
| `POST /interviews/{id}/complete` | Finish and get the result |
| `POST /analyses` | Upload and check a resume |
| `POST /analyses/{id}/assessment` | AI assessment, with an optional job description |
| `GET /dashboard`, `GET /progress`, `GET /ai/usage` | Statistics and AI use |

[backend/README.md](backend/README.md#api) has the full list.

## How scores work

| Score | Rule |
|---|---|
| AI interview answer | Judged by the model from 0 to 100. The server checks the format and range, not the judgement, so it can be wrong. |
| AI interview | Average of its answers, worked out by the server. Empty until every written answer has been evaluated. |
| AI role match | Judged by the model. Quotes that are not in the resume are removed. |
| Question bank answer, technical types | Concepts 45%, depth 20%, structure 15%, clarity 12%, confidence 8%. Style counts for less when few concepts are covered. |
| Question bank answer, HR and behavioral | Depth 35%, structure 35% (behavioral uses STAR), clarity 18%, confidence 12% |
| Question bank interview | Average of its questions |
| Resume | Keywords 40%, ATS checks 30%, structure checks 30% |

In both kinds of interview, skipped questions score zero and recording-only answers are left out. Dashboard and Analytics
never average AI scores with rule-based ones.

Resume results marked "placeholder" come from the old version, which generated scores at random.

## Tests

```bash
cd backend && venv/bin/pip install -r requirements-dev.txt && venv/bin/python -m pytest
cd frontend && npm test && npm run lint
```

They need no API key and make no network calls: AI replies are simulated.

## Known limits

- AI scores can be wrong. A small false claim inside a good answer is sometimes scored too kindly.
- The free Gemini tier allows few requests and is sometimes overloaded.
- There is no password reset, email verification or account deletion yet. The live site is a demo:
  [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#6-before-a-full-public-launch) lists what a full launch needs.

More: [backend](backend/README.md) · [frontend](frontend/README.md) · [deployment](docs/DEPLOYMENT.md) · [demo guide](START_HERE.md)

## License

[MIT](LICENSE) © 2026 Saurabh Soni
