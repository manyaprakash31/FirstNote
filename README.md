# FirstNote

An editorial cold-outreach workspace for engineering job seekers targeting founders of Indian startups. Built with React, TypeScript, Vite, FastAPI, SQLAlchemy, SQLite, Alembic, and Mailpit—with zero paid APIs, API keys, or LLM downloads required.

---

## 60-Second Reviewer Walkthrough

1. **Discover (First Screen):** Open **http://localhost:5173** — browse the **14 verified Indian startups** and click **Try sample profile** (or open **Profile** to upload a PDF résumé).
2. **Confirm Before Matching:** Click **Confirm & Rank Founders** to rank startups deterministically with traceable score breakdowns (*Sector & interest fit*, *Company-fit engineering signals*, and *Shared verified background*).
3. **Inspect Founder Detail:** Click a startup (e.g., **SigNoz**) to view source-backed education/employers, provenance links, and why the match ranked as it did.
4. **Edit in Slide-Over Drawer:** Click **Draft email** beside the founder's name to open the composer drawer (`Esc` closes and returns focus; edits persist per founder when switching).
5. **Review & Test Send:** Review the exact subject, plain-text body, and server-enforced recipient (`firstnote-test@localhost`), check confirmation, and click **Send Test Email**.
6. **Verify Receipt & Mailpit:** Click **View Receipt** (or open **http://localhost:8025** in local Mailpit mode) to confirm the exact message body, then open **Track** (`/track`) to persist an outcome and review notes across reload.

---

## How to Run Locally (Windows PowerShell)

### Option 1 — One-Command Start (Recommended)

From `D:\FirstNote`:

```powershell
cd D:\FirstNote
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

This script ensures `.env`, `.venv`, `node_modules`, Alembic migrations (`0003_session_isolation_and_receipts`), and the 14-startup seed exist, then starts **Mailpit**, **FastAPI**, and **Vite** together.

- **App UI:** http://localhost:5173
- **Mailpit Test Inbox:** http://localhost:8025
- **Backend API Docs:** http://127.0.0.1:8000/docs

*(Press `Ctrl+C` in that PowerShell window to stop all services cleanly.)*

---

### Option 2 — Fresh Clone Setup (Step-by-Step)

Requires **Python 3.12+** and **Node.js 22+**:

1. **Configure `.env` and Python `.venv`:**
   ```powershell
   cd D:\FirstNote
   Copy-Item .env.example .env
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r backend\requirements.txt
   ```
   *(If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `.\.venv\Scripts\python.exe` directly.)*

2. **Run Alembic migrations & idempotent seed:**
   ```powershell
   cd D:\FirstNote\backend
   ..\.venv\Scripts\alembic.exe upgrade head
   ..\.venv\Scripts\python.exe -m app.seed
   ```

3. **Install frontend dependencies:**
   ```powershell
   cd D:\FirstNote\frontend
   npm ci
   ```

4. **Download Mailpit (Windows local SMTP catcher):**
   ```powershell
   New-Item -ItemType Directory -Path D:\FirstNote\.tools\mailpit -Force | Out-Null
   Invoke-WebRequest -Uri "https://github.com/axllent/mailpit/releases/latest/download/mailpit-windows-amd64.zip" -OutFile D:\FirstNote\.tools\mailpit\mailpit.zip
   Expand-Archive -Path D:\FirstNote\.tools\mailpit\mailpit.zip -DestinationPath D:\FirstNote\.tools\mailpit -Force
   ```

5. **Run all 3 services (either `.\start.ps1` or 3 terminals):**
   - **Terminal 1 (Mailpit):** `D:\FirstNote\.tools\mailpit\mailpit.exe --smtp 127.0.0.1:1025 --listen 0.0.0.0:8025`
   - **Terminal 2 (Backend):** `cd D:\FirstNote\backend; ..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
   - **Terminal 3 (Frontend):** `cd D:\FirstNote\frontend; npm run dev`

---

### Option 3 — Docker Compose (Local Mailpit + Persistent SQLite Volume)

```powershell
docker compose up --build
```
- App UI: http://localhost:5173
- Backend API: http://localhost:8000
- Mailpit Inbox (bound to `127.0.0.1` only): http://127.0.0.1:8025

---

## Production Deployment

A multi-stage production [Dockerfile](Dockerfile) builds `frontend/dist` and serves both the static SPA (with deep-link fallback for `/discover`, `/profile`, `/track`) and FastAPI API from a single container on `PORT` (`8000`).

- **Blueprint:** [render.yaml](render.yaml) configures a Free Render Docker web service (`FIRSTNOTE_DATABASE_URL=sqlite:////data/firstnote.db`, `FIRSTNOTE_DELIVERY_MODE=receipt_only`, `FIRSTNOTE_COOKIE_SECURE=true`, health check `/api/health`). Upgrade to `plan: starter` with a `/data` disk for persistent SQLite across restarts.
- **Visitor Isolation:** Each browser visitor receives an `HttpOnly`, `SameSite=Lax` session cookie (`firstnote_sid`) scoping profiles, drafts, and outreach receipts per session. Visitors can click **Reset Session** at any time to clear their own session data.
- **Public Safety:** Mailpit is never exposed in `receipt_only` mode; test sends record an accurate read-only receipt (`Isolated Preview Receipt (no external SMTP sent)`). Persistent SQLite storage across redeploys requires mounting a persistent `/data` disk (without a persistent volume, SQLite resets on container restart).

---

## Environment Variables

Defined in [.env.example](.env.example):

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `FIRSTNOTE_DATABASE_URL` | `sqlite:///./firstnote.db` | SQLAlchemy / Alembic database URL |
| `FIRSTNOTE_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `FIRSTNOTE_COOKIE_SECURE` | `false` | Set `true` behind HTTPS in production |
| `FIRSTNOTE_DELIVERY_MODE` | `smtp` | `"smtp"` (local Mailpit) or `"receipt_only"` (public demo) |
| `FIRSTNOTE_SMTP_HOST` | `localhost` | Local SMTP catcher host |
| `FIRSTNOTE_SMTP_PORT` | `1025` | Local SMTP catcher port |
| `FIRSTNOTE_SMTP_TIMEOUT_SECONDS` | `5.0` | Socket timeout before marking `delivery_uncertain` |
| `FIRSTNOTE_SMTP_FROM_ADDRESS` | `demo-sender@firstnote.local` | Sender address in test emails |
| `FIRSTNOTE_TEST_INBOX_ADDRESS` | `firstnote-test@localhost` | Server-enforced test recipient |
| `FIRSTNOTE_MAILPIT_URL` | `http://localhost:8025` | Local Mailpit UI URL (hidden in `receipt_only`) |

---

## Running Tests, Linting & Security Audits

```powershell
# Backend
cd D:\FirstNote\backend
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\pytest.exe -v
..\.venv\Scripts\pip-audit.exe

# Frontend
cd D:\FirstNote\frontend
npm run lint
npm run typecheck
npm test
npm run build
npm audit

# Live E2E Playwright + Mailpit (when Mailpit, Backend, and Frontend are running)
cd D:\FirstNote\frontend
npx playwright install chromium
npx playwright test
```

---

## Supporting Documents

- [docs/DECISION_LOG.md](docs/DECISION_LOG.md) — Key architectural and product trade-offs
- [.github/workflows/ci.yml](.github/workflows/ci.yml) — CI checks for lint, typecheck, migrations, tests, build, and audits
