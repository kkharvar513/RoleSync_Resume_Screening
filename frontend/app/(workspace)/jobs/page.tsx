"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  apiRequest,
  getActiveTenantId,
  setActiveTenantId,
  type Job,
  type Organization,
} from "@/lib/api";

export default function JobsPage() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [organizationName, setOrganizationName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadWorkspace = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      const availableOrganizations = await apiRequest<Organization[]>("/organizations");
      setOrganizations(availableOrganizations);
      if (availableOrganizations.length === 0) {
        setJobs([]);
        return;
      }

      const currentTenant = getActiveTenantId();
      const selectedOrganization =
        availableOrganizations.find((organization) => organization.organization_id === currentTenant) ??
        availableOrganizations[0];
      setActiveTenantId(selectedOrganization.organization_id);
      setJobs(await apiRequest<Job[]>("/jobs"));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load jobs.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  async function createOrganization(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      const organization = await apiRequest<Organization>("/organizations", {
        method: "POST",
        body: JSON.stringify({ name: organizationName.trim() }),
      });
      setActiveTenantId(organization.organization_id);
      setOrganizationName("");
      await loadWorkspace();
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : "Could not create the organization.");
    } finally {
      setSaving(false);
    }
  }

  async function selectOrganization(organizationId: string) {
    setActiveTenantId(organizationId);
    setError("");
    setLoading(true);
    try {
      setJobs(await apiRequest<Job[]>("/jobs"));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load jobs.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Jobs</div>
      <div className="action-row" style={{ justifyContent: "space-between", marginBottom: 24 }}>
        <h1 style={{ margin: 0 }}>Jobs</h1>
        <Link className="button" href="/jobs/new">Create job</Link>
      </div>
      {error && <div className="error-box" role="alert">{error}</div>}
      {!loading && organizations.length === 0 && (
        <form className="card card-pad grid" onSubmit={createOrganization}>
          <h2>Create your organization</h2>
          <p>Jobs and candidate records are isolated to the organization you create.</p>
          <div className="field">
            <label htmlFor="organizationName">Organization name</label>
            <input
              id="organizationName"
              value={organizationName}
              onChange={(event) => setOrganizationName(event.target.value)}
              minLength={2}
              maxLength={200}
              required
            />
          </div>
          <div><button className="button" type="submit" disabled={saving}>{saving ? "Creating..." : "Create organization"}</button></div>
        </form>
      )}
      {!loading && organizations.length > 1 && (
        <div className="field" style={{ maxWidth: 420, marginBottom: 20 }}>
          <label htmlFor="organization">Organization</label>
          <select
            id="organization"
            value={getActiveTenantId() ?? ""}
            onChange={(event) => void selectOrganization(event.target.value)}
          >
            {organizations.map((organization) => (
              <option key={organization.organization_id} value={organization.organization_id}>{organization.name}</option>
            ))}
          </select>
        </div>
      )}
      {loading ? (
        <section className="card card-pad" aria-live="polite">Loading jobs...</section>
      ) : organizations.length > 0 && jobs.length === 0 ? (
        <section className="card card-pad">
          <div className="empty">
            <h2>No jobs created</h2>
            <p>Create a job and approve versioned requirements before screening resumes.</p>
            <Link className="button" href="/jobs/new">Create your first job</Link>
          </div>
        </section>
      ) : jobs.length > 0 ? (
        <section className="card card-pad">
          <div className="table-wrap">
            <table>
              <thead><tr><th>Job</th><th>Status</th><th>Version</th><th>Requirements</th></tr></thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.job_id}>
                    <td>{job.title}</td>
                    <td>{job.status}</td>
                    <td>{job.version ?? "—"}</td>
                    <td>{job.approved ? "Approved" : "Draft"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </main>
  );
}
