CREATE SCHEMA IF NOT EXISTS private;
REVOKE ALL ON SCHEMA private FROM PUBLIC, anon;
GRANT USAGE ON SCHEMA private TO authenticated;

CREATE OR REPLACE FUNCTION private.has_active_membership(
    target_tenant UUID,
    allowed_roles TEXT[] DEFAULT NULL
)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.memberships m
        WHERE m.tenant_id = target_tenant
          AND m.auth_user_id = auth.uid()
          AND m.active
          AND (allowed_roles IS NULL OR m.role = ANY(allowed_roles))
    );
$$;

REVOKE ALL ON FUNCTION private.has_active_membership(UUID, TEXT[]) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION private.has_active_membership(UUID, TEXT[]) TO authenticated;

DROP POLICY organization_member_select ON organizations;
CREATE POLICY organization_member_select ON organizations
    FOR SELECT USING (private.has_active_membership(id));

DROP POLICY membership_member_select ON memberships;
DROP POLICY membership_owner_write ON memberships;
CREATE POLICY membership_member_select ON memberships
    FOR SELECT USING (
        auth_user_id = (SELECT auth.uid())
        OR private.has_active_membership(tenant_id, ARRAY['owner'])
    );
CREATE POLICY membership_owner_insert ON memberships
    FOR INSERT WITH CHECK (
        private.has_active_membership(tenant_id, ARRAY['owner'])
    );
CREATE POLICY membership_owner_update ON memberships
    FOR UPDATE USING (
        private.has_active_membership(tenant_id, ARRAY['owner'])
    ) WITH CHECK (
        private.has_active_membership(tenant_id, ARRAY['owner'])
    );
CREATE POLICY membership_owner_delete ON memberships
    FOR DELETE USING (
        private.has_active_membership(tenant_id, ARRAY['owner'])
    );

DROP POLICY tenant_job_access ON jobs;
CREATE POLICY tenant_job_access ON jobs
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_job_version_access ON job_versions;
CREATE POLICY tenant_job_version_access ON job_versions
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_requirement_access ON requirements;
CREATE POLICY tenant_requirement_access ON requirements
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_assignment_access ON job_assignments;
CREATE POLICY tenant_assignment_access ON job_assignments
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_audit_read ON audit_events;
CREATE POLICY tenant_audit_read ON audit_events
    FOR SELECT USING (private.has_active_membership(tenant_id));
DROP POLICY tenant_audit_insert ON audit_events;
CREATE POLICY tenant_audit_insert ON audit_events
    FOR INSERT WITH CHECK (private.has_active_membership(tenant_id));

DROP POLICY tenant_resume_access ON resume_documents;
CREATE POLICY tenant_resume_access ON resume_documents
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_extraction_access ON extraction_jobs;
CREATE POLICY tenant_extraction_access ON extraction_jobs
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_evidence_access ON evidence_items;
CREATE POLICY tenant_evidence_access ON evidence_items
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_match_access ON candidate_matches;
CREATE POLICY tenant_match_access ON candidate_matches
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter']));

DROP POLICY tenant_review_access ON human_reviews;
CREATE POLICY tenant_review_access ON human_reviews
    FOR ALL USING (private.has_active_membership(tenant_id))
    WITH CHECK (private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter', 'reviewer']));

DROP FUNCTION public.has_active_membership(UUID, TEXT[]);

CREATE INDEX audit_events_tenant_id_idx ON audit_events(tenant_id);
CREATE INDEX candidate_matches_job_version_id_idx ON candidate_matches(job_version_id);
CREATE INDEX candidate_matches_resume_document_id_idx ON candidate_matches(resume_document_id);
CREATE INDEX evidence_items_tenant_id_idx ON evidence_items(tenant_id);
CREATE INDEX extraction_jobs_tenant_id_idx ON extraction_jobs(tenant_id);
CREATE INDEX human_reviews_resume_document_id_idx ON human_reviews(resume_document_id);
CREATE INDEX human_reviews_tenant_id_idx ON human_reviews(tenant_id);
