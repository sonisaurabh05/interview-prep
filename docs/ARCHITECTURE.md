# Architecture

## System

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

## One answer in an AI interview

```mermaid
sequenceDiagram
    actor C as Candidate
    participant A as API
    participant D as Database
    participant G as Gemini

    C->>A: Submit answer
    A->>D: Save answer, mark "pending", commit
    Note over A,D: No lock is held while the AI works
    A->>G: Question, answer, earlier turns, JSON schema
    alt Valid reply
        G-->>A: Verdict, scores, feedback, next question
        A->>A: Check the format, cap the score to fit the verdict
        A->>D: Save evaluation and next question
        A-->>C: Next question
    else Error, timeout or unusable reply, after retries
        A->>D: Mark "failed" with the reason, without a score
        A-->>C: Explain what happened and offer to try again
    end
```

## Data

```mermaid
erDiagram
    users ||--o| user_settings : has
    users ||--o{ interview_sessions : takes
    interview_sessions ||--|{ interview_questions : contains
    users ||--o{ analyses : "uploads resumes for"
    users ||--o{ ai_calls : "uses AI, counted in"
```

## Decisions

| Decision | Reason |
|---|---|
| AI and rule-based scores are never mixed | They measure different things. Every result names its source. |
| A failed AI request gives no score | A made-up score is worse than none |
| The evaluation and next question come from one request | Half the quota, and the follow-up fits the feedback |
| The server averages scores and caps them by verdict | The model sometimes wrote "you skipped half" and still gave 80 |
| Resumes are read in a separate process without access to keys | A crafted file can hang or crash a parser |
| One API process | Rate limits and quota pauses live in memory. More processes need a shared store such as Redis. |
| Plain HTTPS calls instead of provider SDKs | Three providers share one small interface, and tests need no network |
