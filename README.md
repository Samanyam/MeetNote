# MeetNote — AI Meeting Assistant

MeetNote is a production-grade AI Meeting Assistant that automatically joins online
meetings (Zoom / Microsoft Teams / Google Meet), listens in real time, transcribes
speech, performs speaker diarization, and generates structured **Minutes of Meeting
(MoM)** with zero user interaction. The bot joins as a silent participant named
**"AI Notetaker"**.

```
                         ┌──────────────────────────────────────────────┐
                         │                  Frontend (Next.js)           │
                         │  Dashboard · Live Transcript · MoM Viewer     │
                         └───────────────┬──────────────────────────────┘
                                         │ REST + WebSocket
                         ┌───────────────▼──────────────────────────────┐
                         │              FastAPI Backend                  │
                         │  Auth · Meetings API · WS Stream · Exports    │
                         └───┬───────┬───────┬───────┬───────┬──────────┘
                             │       │       │       │       │
                  ┌──────────▼─┐ ┌───▼────┐ ┌▼──────┐ ┌▼─────┐ ┌▼────────┐
                  │ Bot Service│ │ Audio  │ │ Trans-│ │  AI  │ │ Storage │
                  │ (Zoom/Teams│ │Processor│ │cription│ │Summa-│ │ Service │
                  │ /Meet)     │ │        │ │+Diariz│ │rizer │ │         │
                  └──────┬─────┘ └───┬────┘ └───┬───┘ └──┬───┘ └────┬────┘
                         │           │          │        │          │
                         └───────────┴────►  Redis (pub/sub)  ◄──────┘
                                         (message queue / streaming)
                                                  │
                                          Celery worker → MySQL
                                        (meetings, transcripts, MoM)
```

## Modules

| Service | Responsibility |
|---|---|
| **Bot Service** | Joins meetings via official APIs (Zoom Meeting SDK, MS Graph cloud-communications, Google Meet) with a headless fallback. Handles auth, waiting rooms, invite-based joins. |
| **Audio Processor** | Captures meeting audio (platform APIs preferred, loopback/virtual-device fallback), resamples, and chunks into 5–10s frames for streaming. |
| **Transcription Service** | Whisper (local/`faster-whisper`) or Azure Speech-to-Text. Maintains a continuous transcript buffer. |
| **Diarization Service** | Speaker separation via `pyannote.audio` or API; maps speakers to participant names. |
| **AI Summarizer** | Claude-powered incremental + final summarization, decisions, action items (owner/deadline). |
| **Storage Service** | Persists meetings, transcripts, MoM; PDF & DOCX rendering + S3 upload. |
| **Notification Service** | Auto-send MoM via Email (SendGrid) and Slack. |
| **Calendar Service** | Auto-detect video links in Google Calendar / Outlook and schedule the bot. |

## Tech stack

- **Backend:** FastAPI, SQLAlchemy (async), MySQL, Redis (pub/sub), Celery, Whisper, pyannote, Anthropic Claude.
- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind CSS, shadcn/ui, Framer Motion.
- **Infra:** Docker + docker-compose; deployable to AWS ECS/Fargate or Azure Container Apps.

## Quick start (local, Docker)

```bash
cd MeetNote
cp .env.example .env                              # fill in API keys (backend + infra)
cp frontend/.env.local.example frontend/.env.local
docker compose up --build
```

- Frontend: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs
- Celery Flower (task monitor): http://localhost:5555

## Local dev (without Docker)

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
# In a second terminal — Celery worker for final MoM generation:
celery -A app.worker.celery_app worker --loglevel=info
```

**Frontend**
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

You need MySQL (already installed on your machine) and Redis running. For Redis you can use
`docker compose up redis`, or run the full stack — including a MySQL container — with
`docker compose up`.

**First-time MySQL setup** (using your local MySQL):
```sql
CREATE DATABASE meetnote CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Then set `DATABASE_URL` in `.env` to match your local credentials, e.g.
`mysql+aiomysql://root:yourpassword@localhost:3306/meetnote?charset=utf8mb4`.
Tables are auto-created on backend startup.

## How a meeting flows

1. `POST /api/meetings` with a meeting link (or it's picked up from a connected calendar).
2. Bot Service dispatches a join job to Redis → bot joins as **AI Notetaker**.
3. Audio Processor streams chunks → Transcription + Diarization → transcript buffer.
4. Transcript segments are pushed to clients over **WebSocket** and to the AI Summarizer.
5. AI Summarizer emits incremental summaries during the meeting.
6. On meeting end, the final structured **MoM** is generated, stored, and auto-sent.

## Configuration

All secrets live in `backend/.env` (see `.env.example`). Nothing is committed.
OAuth is used for provider auth; JWTs secure API endpoints; tokens are encrypted at rest.

## Deployment

**AWS** — Backend + Celery worker on ECS Fargate (shared image), frontend on ECS/Amplify,
MySQL on RDS, Redis on ElastiCache, exports in S3, optional GPU (g4dn) for Whisper.

**Azure** — Backend on Container Apps, Azure Database for MySQL, Azure Cache for Redis,
Azure Speech for STT (`AZURE_SPEECH_*`), Teams bot via Azure Bot Service.

All services are containerized; `docker compose up --build` runs the full stack locally.

## Security

- OAuth2 + JWT bearer auth on all REST endpoints (`/auth/login` issues tokens).
- Per-user meeting ownership enforced in every query.
- Secrets supplied via environment variables only — nothing committed.
- CORS restricted to `ALLOWED_ORIGINS`.
- Provider OAuth tokens stored in DB JSON columns; rotate via each provider's refresh flow.

> **Note on bots:** Each platform has Terms of Service governing recording/bots. MeetNote
> uses official SDKs/APIs where available and requires meeting-host consent. The
> `bot_service` adapters are structured for credentialed production use; the headless
> fallback is provided for environments where SDK access isn't provisioned.
