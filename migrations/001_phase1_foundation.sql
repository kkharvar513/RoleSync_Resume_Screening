CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE memberships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    auth_user_id UUID NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner', 'recruiter', 'reviewer')),
    active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, auth_user_id)
);

CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);

CREATE TABLE job_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    job_id UUID NOT NULL,
    version INTEGER NOT NULL,
    jd_text TEXT NOT NULL,
    approved_by UUID,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, job_id, version),
    FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id)
);

CREATE TABLE requirements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    job_version_id UUID NOT NULL,
    type TEXT NOT NULL,
    canonical_key TEXT NOT NULL,
    mandatory BOOLEAN NOT NULL DEFAULT false,
    weight NUMERIC(5,2) NOT NULL CHECK (weight >= 0),
    criteria_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id, job_version_id) REFERENCES job_versions(tenant_id, id)
);

CREATE TABLE job_assignments (
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    job_id UUID NOT NULL,
    user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, job_id, user_id),
    FOREIGN KEY (tenant_id, job_id) REFERENCES jobs(tenant_id, id)
);

CREATE TABLE audit_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    actor_id UUID,
    action TEXT NOT NULL,
    resource_id TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX jobs_tenant_status_idx ON jobs(tenant_id, status);
CREATE INDEX job_versions_tenant_job_idx ON job_versions(tenant_id, job_id);
CREATE INDEX requirements_tenant_version_idx ON requirements(tenant_id, job_version_id);

CREATE OR REPLACE FUNCTION has_active_membership(target_tenant UUID, allowed_roles TEXT[] DEFAULT NULL)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM memberships m
        WHERE m.tenant_id = target_tenant
          AND m.auth_user_id = auth.uid()
          AND m.active
          AND (allowed_roles IS NULL OR m.role = ANY(allowed_roles))
    );
$$;

REVOKE ALL ON FUNCTION has_active_membership(UUID, TEXT[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION has_active_membership(UUID, TEXT[]) TO authenticated;

ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY organization_member_select ON organizations
    FOR SELECT USING (has_active_membership(id));

CREATE POLICY membership_member_select ON memberships
    FOR SELECT USING (
        auth_user_id = auth.uid()
        OR has_active_membership(tenant_id, ARRAY['owner'])
    );

CREATE POLICY membership_owner_write ON memberships
    FOR ALL USING (
        has_active_membership(tenant_id, ARRAY['owner'])
    ) WITH CHECK (
        has_active_membership(tenant_id, ARRAY['owner'])
    );

CREATE POLICY tenant_job_access ON jobs
    FOR ALL USING (
        has_active_membership(tenant_id)
    ) WITH CHECK (
        has_active_membership(tenant_id, ARRAY['owner', 'recruiter'])
    );

CREATE POLICY tenant_job_version_access ON job_versions
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_requirement_access ON requirements
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_assignment_access ON job_assignments
    FOR ALL USING (has_active_membership(tenant_id))
    WITH CHECK (has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

CREATE POLICY tenant_audit_read ON audit_events
    FOR SELECT USING (has_active_membership(tenant_id));

CREATE POLICY tenant_audit_insert ON audit_events
    FOR INSERT WITH CHECK (has_active_membership(tenant_id));
