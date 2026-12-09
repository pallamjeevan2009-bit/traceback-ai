# TraceBack AI — AI-Powered Lost & Found Management Platform

TraceBack AI is a production-structured, multi-agent Lost & Found platform built with **React + TypeScript + Tailwind CSS + Recharts** on the frontend and **FastAPI + SQLAlchemy + PostgreSQL/pgvector + Celery/Redis + Google Gemini** on the backend.

## Key Features

- **7 Autonomous AI Agents & Orchestrator** ([orchestrator.py](backend/app/agents/orchestrator.py)):
  1. `ReportAnalysisAgent` — Extracts structured attributes, detects incomplete reports, generates 384-d semantic text embeddings.
  2. `ImageIntelligenceAgent` — Analyzes uploaded photographs (Gemini Vision when `GEMINI_API_KEY` is configured, or clearly labelled `dev_fallback` local CV analyzer) and stores 512-d visual embeddings.
  3. `MatchmakingAgent` — Computes 7-dimension weighted hybrid matching:
     `Image (30%) + Description (25%) + Category (10%) + Colour (10%) + Location (10%) + Time (5%) + Features (10%)`.
  4. `OwnershipVerificationAgent` — Generates blind ownership challenge questions, evaluates answers against Fernet-encrypted `private_features`, enforces attempt limits, and escalates borderline claims.
  5. `NotificationAgent` — Sends deduplicated in-app, email, and real-time WebSocket notifications.
  6. `RecoveryCoordinationAgent` — Manages the 9-stage recovery lifecycle, safe public handover suggestions, recovery agent assignment, protected messaging, and dual-party return confirmation.
  7. `FraudDetectionAgent` — Flags duplicate submissions, submission bursts, and repeated verification failures for administrator review.
- **4 Role-Based Dashboards**:
  - Regular User (`/dashboard`)
  - Administrator (`/admin`) with Recharts analytics, user/report/match/category management, verification review, fraud alerts, and AI agent logs
  - Organization / Institution Manager (`/organization`)
  - Recovery Agent (`/recovery-agent`)
- **Security & Privacy**:
  - Argon2/bcrypt password hashing, JWT auth with logout token revocation (`revoked_tokens`), RBAC, rate limiting, magic-byte file upload validation, Fernet encryption for private verification secrets, PII redaction, and automatic central-region privacy blur on Identity Cards & Documents.

## Local Quick Start (Without Docker)

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env` in the repository root (default `DATABASE_URL=sqlite:///./traceback_dev.db` works out of the box, or set PostgreSQL + pgvector).

Run database migrations or start the API (which initializes tables and seeds demo accounts automatically):
```bash
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Seeded Demo Accounts (Password: `Password123!`)
- **Regular User**: `student@traceback.ai`
- **Administrator**: `admin@traceback.ai`
- **Organization Manager**: `org@traceback.ai`
- **Recovery Agent**: `agent@traceback.ai`

## Docker / Production Deployment (PostgreSQL + pgvector + Redis + Celery)
```bash
cp .env.example .env
# Add GEMINI_API_KEY, CLOUDINARY_*, and production JWT_SECRET_KEY in .env
docker compose up --build
```
Run Alembic migrations against PostgreSQL:
```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.database.seed
```

## Running Automated Tests
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```
