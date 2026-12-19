# Phase Status

## Implemented in the API

- Supabase JWT verification and authenticated organization onboarding.
- PostgreSQL persistence for jobs, versioned requirements, resume text, screening evidence, reviews, and CSV export.
- Active membership and role checks for tenant-scoped API access.
- Deterministic keyword matching that surfaces evidence and unknowns and always requires human review.
- Candidate deletion from the PostgreSQL records.
- In the current source branch, authenticated multi-file upload and extraction for PDF, DOCX, PPTX, TXT, PNG, JPG, and TIFF; extracted text and file names are stored, not original file bytes.
- Scanned PDF and image OCR is implemented with local Tesseract support in the Docker image; this has not been verified on the deployed Render service.
- No candidate demo or seed data is added to the application.

## Deployment and verification

- Render service is live at `https://rolesync-resume-screening.onrender.com`.
- Live `/health` responds with `{"status":"ok","api_version":"v1"}`.
- `DATABASE_URL` and `SUPABASE_URL` are configured in Render; secret values were not accessed.
- Supabase project is active; migrations 001-004 are applied and schema tables have RLS enabled.
- Supabase security advisor reports no lints after the RLS helper was moved out of the exposed `public` schema.
- The backend test suite passes locally: 9 tests. The frontend production static export also passes.
- The latest deployed backend commit is `1087ab3`; its automatic Render deployment succeeded.
- The frontend production build exports static files successfully and now calls authenticated API routes for workspace, jobs, text intake, screening, and human review.
- Production database read/write, real Supabase token validation, tenant-isolation behavior, and frontend-to-API workflows have not yet been verified.
- The new upload API is on the feature branch only; Render has not deployed it. Local backend tests and the frontend production build must pass before any deployment.

## Remaining work

- Deploy the frontend static site and configure its public Supabase/API environment.
- Set the frontend's exact origin in backend CORS and Supabase Auth redirect settings.
- Verify production database connectivity, real Supabase token validation, and tenant isolation with synthetic data.
- Deploy and verify the file upload API, including Tesseract OCR, on the Render service.
- Add private Storage for original files and a durable processing worker if retaining originals or larger batches is required.
- Complete independent security/privacy review, RLS validation, monitoring, retention, and backup checks before using real candidate data.

Do not upload real resumes until these remaining security and privacy checks are complete.
