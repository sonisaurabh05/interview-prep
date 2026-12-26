# Deployment

The Docker setup runs the web app, API and PostgreSQL on one machine. It was built and tested locally on 2026-12-26.
**It has not been deployed to a public server yet.** Sections marked *not tested* are guidance only.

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

## 3. Separate hosting *(not tested)*

| Part | Needs |
|---|---|
| **Frontend** on a static host | Build with `VITE_API_BASE_URL=https://api.example.com/api/v1 npm run build` and publish `dist/`. Send unknown paths to `index.html`. Copy the security headers from `frontend/nginx.conf`, and add the API's address to `connect-src`. |
| **Backend** on a container host | Build `backend/Dockerfile`. Run `alembic upgrade head` before each release. Mount a persistent disk at `/data/uploads`, or uploads vanish at every restart. Run one instance only. Allow requests of 200 seconds. |
| **Database** | A managed PostgreSQL. Change its address from `postgres://` to `postgresql+psycopg://`. |

Backend settings: `DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS=https://your-frontend`, `AI_PROVIDER`, `GEMINI_API_KEY`.
Set `FORWARDED_ALLOW_IPS` to the host's proxy address. `*` is safe only if that proxy replaces `X-Forwarded-For`:
otherwise anyone can avoid the sign-in limit.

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

## 6. Before the public can sign up

These are **not built or not decided yet**:

- [ ] Privacy policy and consent. On Gemini's free tier, Google may use what users send to improve its products.
- [ ] A paid AI quota, or a small user group. The free limit was 15 requests a minute for the whole server.
- [ ] Password reset, email verification and account deletion
- [ ] A limit on stored recordings per user. Watch the disk until then.
- [ ] Monitoring and automatic backups. `GET /api/v1/health` also checks the database.
- [ ] People checking a larger sample of AI scores

Known security trade-offs: sign-in tokens are kept in the browser's `localStorage`, protected by a content security policy
that forbids foreign scripts. Rate limits are kept in memory, so they reset when the API restarts.
