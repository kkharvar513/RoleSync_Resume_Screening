# Phase Status

## Implemented in the API

- Supabase JWT verification and authenticated organization onboarding.
- PostgreSQL persistence for jobs, versioned requirements, resume text, screening evidence, reviews, and CSV export.
- Active membership and role checks for tenant-scoped API access.
- Deterministic keyword matching that surfaces evidence and unknowns and always requires human review.
- Candidate deletion from the PostgreSQL records.
- Authenticated multi-file upload and extraction for PDF, DOCX, PPTX, TXT, PNG, JPG, and TIFF is deployed; extracted text and file names are stored, not original file bytes.
- Scanned PDF and image OCR uses local Tesseract in the Docker image; Tesseract availability on the live Render runtime has not been verified.
- No candidate demo or seed data is added to the application.

## Deployment and verification

- Render service is live at `https://rolesync-resume-screening.onrender.com`.
- Live `/health` responds with `{"status":"ok","api_version":"v1"}`.
- `DATABASE_URL` and `SUPABASE_URL` are configured in Render; secret values were not accessed.
- Supabase project is active; migrations 001-004 are applied and schema tables have RLS enabled.
- Supabase security advisor reports no lints after the RLS helper was moved out of the exposed `public` schema.
- The backend test suite passes locally: 23 tests. The frontend production build and GitHub CI pass.
- The Vercel production deployment and feature-branch preview are READY at commit `16b2e82`.
- The live Render OpenAPI document exposes `POST /api/v1/resumes/upload`; health checks and CORS preflights for Vercel production and preview origins pass.
- Production environment variables are configured in Vercel. Supabase Auth redirect allowlisting, authenticated database writes, real token validation, tenant isolation, and the complete frontend-to-API workflow are not yet verified.
- The deployed Render runtime's Docker/Tesseract availability is not confirmed, so OCR on the live service remains unverified.

## Remaining work

- Verify Supabase Auth redirect allowlisting for the Vercel production domain.
- Verify a complete authenticated job-to-resume upload flow and production database writes using the owner's authorized account.
- Confirm Tesseract availability on Render and validate OCR output against the original document.
- Add private Storage for original files and a durable processing worker if retaining originals or larger batches is required.
- Complete independent security/privacy review, RLS validation, monitoring, retention, and backup checks before uploading third-party candidate data.

Do not upload third-party resumes until these remaining security and privacy checks are complete.
