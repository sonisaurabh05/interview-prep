# Deployment

The Docker setup runs the web app, API and PostgreSQL on one machine. It was built and tested locally on 2026-12-26.
The [live demo](https://interview-prep-saurabh.vercel.app) uses separate free hosts instead: see section 3.

## 1. Try it on your computer

You need Docker with Compose.

```bash
cp .env.docker.example .env.docker
openssl rand -hex 32     # run twice: for POSTGRES_PASSWORD and JWT_SECRET_KEY
docker compose --env-file .env.docker up -d --build
```

Open http://localhost:8080. Database migrations run by themselves before the API starts. The database is new and empty:
your local SQLite data is not copied.

| Task | Command |
|---|---|
| Status | `docker compose --env-file .env.docker ps` |
| Logs | `docker compose --env-file .env.docker logs -f api` |
| Check the AI key (one real request) | `docker compose --env-file .env.docker exec api python check_ai.py` |
| Stop, keep the data | `docker compose --env-file .env.docker down` |

**`down -v` deletes the database and every upload.**

## 2. Put it on a server

Any Linux machine with Docker works. Servers and domains usually cost money. *The HTTPS proxy was tested locally, not with
a real domain.*

1. Point your domain at the server. Open only ports 22, 80 and 443 in its firewall.
2. Copy the project there without `.env` files, databases or uploads (`git clone` does this). Create `.env.docker` on the
   server with **new** secrets, then run `chmod 600 .env.docker`.
3. Start it as above. The app listens on `127.0.0.1:8080` only.
4. Install [Caddy](https://caddyserver.com), which gets HTTPS certificates by itself. Use this `/etc/caddy/Caddyfile`:

   ```
   interview.example.com {
       header Strict-Transport-Security "max-age=31536000"
       reverse_proxy 127.0.0.1:8080
   }
   ```
5. Tell the web container to trust that proxy. Otherwise all visitors share one rate limit:

   ```bash
   docker network inspect interview-prep_default -f '{{(index .IPAM.Config 0).Gateway}}'
   # put the address in .env.docker as TRUSTED_PROXY=..., then:
   docker compose --env-file .env.docker up -d web
   ```

HTTPS is required: browsers only allow the microphone on secure pages.

## 3. Free hosting: the live demo

| Part | Where | Settings |
|---|---|---|
| **Frontend** | Vercel, Hobby plan | `frontend/vercel.json`: security headers and the API's address, which appears there twice |
| **Backend** | Render, free Docker service in Singapore | Root directory `backend`, health check `/api/v1/health`. The container updates the database when it starts. |
| **Database** | Neon, free plan in Singapore | Use its address with `postgresql+psycopg://` instead of `postgresql://` |

Settings on Render: `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `AI_PROVIDER=gemini`, `PORT=8000`,
`CORS_ORIGINS=https://interview-prep-saurabh.vercel.app` and `CLIENT_IP_HEADER=CF-Connecting-IP`. Without the last one, all visitors
share one sign-in limit.

**Publish a change.** Pushing to GitHub does not update the live site by itself:

```bash
render deploys create SERVICE_ID          # backend. The ID is in the address of its Render page.
cd frontend && npx vercel deploy --prod   # website
```

**Limits of the free plans**, as listed on 2026-12-26:

- Render stops the server after 15 minutes without visitors. Waking it takes about a minute, and the site says so.
- Uploaded resumes and recordings are lost whenever the server restarts. Accounts, answers, scores and reports are kept.
- Render allows 750 hours a month for all free services together. Neon allows about 400 hours at the smallest size.
  Do not use a service that keeps the server awake: its health check also keeps the database running.

## 4. Backups

```bash
dc() { docker compose --env-file .env.docker "$@"; }
dc exec -T db pg_dump -U interview -Fc interview_prep > db-$(date +%F).dump
dc exec -T api tar -C /data -cf - uploads > uploads-$(date +%F).tar
```

Restore into a new, empty installation:

```bash
dc exec -T db pg_restore -U interview -d interview_prep --clean --if-exists < db-2026-12-26.dump
dc exec -T api tar -C /data -xf - < uploads-2026-12-26.tar
```

Backups contain resumes. Store them encrypted, away from the server, and never in Git.

## 5. Update

Back up first. Then `git pull` and `docker compose --env-file .env.docker up -d --build`.

## 6. Before a full public launch

These are **not built or not decided yet**:

- [ ] Privacy policy and consent. On Gemini's free tier, Google may use what users send to improve its products.
- [ ] A paid AI quota, or a small user group. The free limit was 15 requests a minute for the whole server.
- [ ] Password reset, email verification and account deletion
- [ ] A limit on stored recordings per user. Watch the disk until then.
- [ ] Monitoring and automatic backups. `GET /api/v1/health` also checks the database.
- [ ] People checking a larger sample of AI scores

Known security trade-offs: sign-in tokens are kept in the browser's `localStorage`, protected by a content security policy
that forbids foreign scripts. Rate limits are kept in memory, so they reset when the API restarts.
