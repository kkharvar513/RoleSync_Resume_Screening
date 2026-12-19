ALTER TABLE resume_documents
    ADD CONSTRAINT resume_documents_tenant_id_id_key UNIQUE (tenant_id, id),
    ADD CONSTRAINT resume_documents_tenant_job_version_fkey
        FOREIGN KEY (tenant_id, job_version_id)
        REFERENCES job_versions(tenant_id, id)
        ON DELETE CASCADE;

ALTER TABLE extraction_jobs
    ADD CONSTRAINT extraction_jobs_tenant_document_fkey
        FOREIGN KEY (tenant_id, resume_document_id)
        REFERENCES resume_documents(tenant_id, id)
        ON DELETE CASCADE;

ALTER TABLE evidence_items
    ADD CONSTRAINT evidence_items_tenant_document_fkey
        FOREIGN KEY (tenant_id, resume_document_id)
        REFERENCES resume_documents(tenant_id, id)
        ON DELETE CASCADE;

ALTER TABLE candidate_matches
    ADD CONSTRAINT candidate_matches_tenant_job_version_fkey
        FOREIGN KEY (tenant_id, job_version_id)
        REFERENCES job_versions(tenant_id, id)
        ON DELETE CASCADE,
    ADD CONSTRAINT candidate_matches_tenant_document_fkey
        FOREIGN KEY (tenant_id, resume_document_id)
        REFERENCES resume_documents(tenant_id, id)
        ON DELETE CASCADE;

ALTER TABLE human_reviews
    ADD CONSTRAINT human_reviews_tenant_document_fkey
        FOREIGN KEY (tenant_id, resume_document_id)
        REFERENCES resume_documents(tenant_id, id)
        ON DELETE CASCADE,
    ADD CONSTRAINT human_reviews_tenant_reviewer_fkey
        FOREIGN KEY (tenant_id, reviewer_id)
        REFERENCES memberships(tenant_id, auth_user_id);

DROP POLICY tenant_review_access ON human_reviews;
CREATE POLICY tenant_review_select ON human_reviews
    FOR SELECT USING (private.has_active_membership(tenant_id));
CREATE POLICY tenant_review_insert ON human_reviews
    FOR INSERT WITH CHECK (
        private.has_active_membership(tenant_id, ARRAY['owner', 'recruiter', 'reviewer'])
        AND reviewer_id = (SELECT auth.uid())
    );
