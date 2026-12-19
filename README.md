# RoleSync

RoleSync is an evidence-first recruitment workspace. It is intended to help recruiters review resume evidence against approved job requirements, while leaving shortlisting decisions to people.

> **Project status:** Phase 1 foundation and UI scaffold. This repository is a work in progress, not a production-ready recruitment system. Authentication UI and API routes are present, but database persistence, verified organization membership, full role-based access, and candidate processing are not complete. Do not upload real candidate data.

## Principles

- Show criterion-level evidence, unknowns, and gaps instead of inventing resume content.
- Keep human reviewers responsible for shortlist decisions.
- Do not automate rejection or infer protected or irrelevant personal traits.
- Keep original documents private and avoid resume text in operational logs.

## What is in this repository

### Phase 1 foundation

- Next.js App Router frontend with responsive RoleSync design tokens.
- Initial workspace routes for overview, jobs, candidates, processing, model lab, settings, and sign-in.
- Job creation form with input validation.
- FastAPI API skeleton, health endpoint, draft-job and requirement routes.
- Initial PostgreSQL migration for organizations, memberships, jobs, job versions, requirements, assignments, and audit events.
- Supabase magic-link sign-in UI.
- Dockerfiles, Docker Compose, backend API tests, and GitHub Actions CI.

### Not implemented yet

- Persisting jobs and requirements to PostgreSQL.
- End-to-end Supabase JWT verification and active membership/role authorization on every API request.
- Complete RLS policies and verified cross-tenant API/storage/vector isolation.
- Resume uploads, parsing/OCR, durable worker, evidence extraction, matching, scoring, reviews, and exports.
- Production deployment, backups, monitoring, and security review.

The API currently returns scaffold responses; successful API calls do not mean job data has been saved. The frontend shows honest empty or unavailable states for later-phase features.

## Architecture target

```text
Browser → Next.js (Vercel) → FastAPI (separate API host)
                         ↘ Supabase Auth
FastAPI / worker → Supabase PostgreSQL and private Storage
```

The browser should only receive the Supabase project URL and publishable/anon key. Never put a Supabase service-role key, database password, or JWT signing secret in a `NEXT_PUBLIC_*` variable or frontend bundle.

## Repository layout

```text
frontend/                 Next.js application
  app/                    App Router pages and global design system
  lib/                    Frontend service clients
backend/                  FastAPI service
  app/                    API, configuration, and application entry point
  tests/                  API tests
migrations/               PostgreSQL SQL migrations
docs/                     Phase status and implementation notes
.github/workflows/        CI workflow
docker-compose.yml        Local frontend and API containers
```

## Requirements

- Node.js 20 or newer and npm
- Python 3.11 or newer
- Docker Desktop is optional
- A Supabase project is needed to test magic-link sign-in and apply the database migration

## Run locally on Windows

Run commands from the repository root in PowerShell.

### Frontend

```powershell
cd frontend
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). Without Supabase environment variables, sign-in reports that Supabase is not configured; this is intentional.

### Backend API

Open a second PowerShell terminal:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

- Health check: [http://localhost:8000/health](http://localhost:8000/health)
- Interactive API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

The current job endpoints are scaffolding and do not yet persist data. Configure and verify authentication and tenant authorization before exposing the API to users.

### Docker Compose

From the repository root:

```powershell
docker compose up --build
```

- Frontend: [http://localhost:3000](http://localhost:3000)
- API: [http://localhost:8000](http://localhost:8000)

## Environment variables

Copy the relevant examples and fill in values from your own Supabase project:

| File | Variable | Purpose |
|---|---|---|
| `frontend/.env.local` | `NEXT_PUBLIC_API_URL` | API base URL |
| `frontend/.env.local` | `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL |
| `frontend/.env.local` | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Browser-safe Supabase publishable/anon key |
| `backend/.env` | `DATABASE_URL` | PostgreSQL connection string |
| `backend/.env` | `SUPABASE_URL` | Supabase project URL |
| `backend/.env` | `SUPABASE_JWT_SECRET` | Backend-only signing secret for the current JWT validation scaffold |
| `backend/.env` | `ALLOWED_ORIGIN` | Exact frontend origin allowed by CORS |

Never commit `.env`, `.env.local`, database URLs, private keys, service-role keys, real resumes, or candidate data. The example files intentionally contain blank credentials.

## Database setup

The current schema is in [`migrations/001_phase1_foundation.sql`](migrations/001_phase1_foundation.sql). For a Supabase prototype:

1. Create a Supabase project.
2. Open **SQL Editor** in the Supabase dashboard.
3. Review and run the migration SQL.
4. Configure Auth redirect URLs for local development and the deployed frontend.
5. Add the project URL and browser-safe key to the frontend environment.

This is an initial schema, not a completed security boundary. The RLS policies and API authorization have not been independently validated for complete tenant isolation. Do not treat the current migration as production-ready.

## Deploy the frontend to Vercel

The repository is a monorepo. When importing it into Vercel, set the project **Root Directory** to `frontend`. Vercel should detect Next.js and use the package scripts (`npm run build`, `npm run start`).

Add these Vercel project environment variables:

- `NEXT_PUBLIC_API_URL` - set to the deployed API URL when the backend is ready.
- `NEXT_PUBLIC_SUPABASE_URL` - Supabase project URL.
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` - browser-safe Supabase key.

Then deploy the `main` branch from Vercel. Git integration can build deployments on pushes and provide preview deployments. The FastAPI backend is a separate service and is **not** deployed by setting the Vercel project root to `frontend`; host it separately after API authentication and persistence are ready.

Official guide: [Deploying GitHub projects with Vercel](https://vercel.com/docs/git/vercel-for-github).

## Free database recommendation

**Recommended for this project: Supabase Free.** RoleSync already plans to use Supabase Auth, private Storage, PostgreSQL, and `pgvector`, so one Supabase project fits the architecture better than a database-only service. The current published Free plan includes a 500 MB database and 1 GB file storage; free projects can pause after a week of inactivity and the plan is limited to two active projects. Check the [current Supabase pricing and limits](https://supabase.com/pricing) before relying on them.

**Alternative: Neon Free** if you only need hosted PostgreSQL. Neon currently lists 1 GB storage per project, 100 compute-hours per project per month, and scale-to-zero after inactivity. It does not replace the Supabase Auth and private file-storage pieces in this architecture. See [Neon plans](https://neon.com/docs/introduction/plans).

Free tiers are suitable for development and synthetic demo data, not a promise of production availability or backup coverage. Because this app is intended to handle resumes and other personal data, use synthetic fixtures until privacy, access controls, retention, deletion, backups, and applicable legal obligations are reviewed.

## Tests and checks

### Frontend production build

```powershell
cd frontend
npm ci
npm run build
```

### Backend tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
```

The Phase 1 handoff records the latest validation in [`docs/PHASE_STATUS.md`](docs/PHASE_STATUS.md). GitHub Actions runs backend tests and the frontend production build on pushes and pull requests.

## Roadmap

1. **Foundation & UI** - complete the project scaffold, real Auth, tenant isolation, job CRUD, and approved requirements.
2. **Ingestion & NLP** - add safe uploads, durable worker, document parsers/OCR, extraction evidence, and offline model experiments.
3. **Matching & workflow** - add evidence-based scoring, candidate comparison, corrections, human review, and exports.
4. **Release & QA** - complete privacy/security, validation, accessibility, deployment, and handover checks.

Development is phase-gated: review and approve the handoff before starting the next phase. See [`docs/PHASE_STATUS.md`](docs/PHASE_STATUS.md).

## License and data

No license has been selected yet. Do not assume this code is licensed for reuse. Do not commit real candidate data, credentials, or confidential material.
