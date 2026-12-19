CREATE TABLE resume_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    job_version_id UUID NOT NULL,
    storage_path TEXT,
    original_filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    extracted_text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('uploaded', 'processing', 'needs_review', 'reviewed', 'failed', 'deleted')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE extraction_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    resume_document_id UUID NOT NULL REFERENCES resume_documents(id) ON DELETE CASCADE,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'needs_review', 'completed', 'failed')),
    parser_name TEXT,
    error_code TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evidence_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    resume_document_id UUID NOT NULL REFERENCES resume_documents(id) ON DELETE CASCADE,
    criterion_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('supported', 'unknown')),
    evidence_text TEXT NOT NULL,
    source_location TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE candidate_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    job_version_id UUID NOT NULL REFERENCES job_versions(id) ON DELETE CASCADE,
    resume_document_id UUID NOT NULL REFERENCES resume_documents(id) ON DELETE CASCADE,
    score NUMERIC(5,2) NOT NULL CHECK (score >= 0 AND score <= 100),
    result_status TEXT NOT NULL DEFAULT 'human_review_required',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, job_version_id, resume_document_id)
);

CREATE TABLE human_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    resume_document_id UUID NOT NULL REFERENCES resume_documents(id) ON DELETE CASCADE,
    reviewer_id UUID NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('confirmed', 'needs_correction', 'unknown')),
    corrections JSONB NOT NULL DEFAULT '{}'::jsonb,
    reviewer_note TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX resume_documents_tenant_job_idx ON resume_documents(tenant_id, job_version_id);
CREATE INDEX extraction_jobs_document_idx ON extraction_jobs(resume_document_id);
CREATE INDEX evidence_items_document_idx ON evidence_items(resume_document_id);
CREATE INDEX candidate_matches_tenant_job_idx ON candidate_matches(tenant_id, job_version_id);

ALTER TABLE resume_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE extraction_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE evidence_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE candidate_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE human_reviews ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_resume_access ON resume_documents
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_extraction_access ON extraction_jobs
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_evidence_access ON evidence_items
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_match_access ON candidate_matches
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_review_access ON human_reviews
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter', 'reviewer']));
