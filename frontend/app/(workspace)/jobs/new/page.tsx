"use client";

import { useState } from "react";
import { z } from "zod";
import { apiRequest, type Job } from "@/lib/api";

const jobSchema = z.object({
  title: z.string().trim().min(2, "Enter a job title"),
  jd_text: z.string().trim().min(20, "Enter at least 20 characters of job description"),
});

export default function NewJobPage() {
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [job, setJob] = useState<Job | null>(null);

  async function createJob(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const form = new FormData(event.currentTarget);
    const result = jobSchema.safeParse({
      title: form.get("title"),
      jd_text: form.get("jd_text"),
    });
    if (!result.success) {
      setError(result.error.issues[0]?.message ?? "Invalid job details");
      return;
    }

    setSaving(true);
    try {
      const created = await apiRequest<Job>("/jobs", {
        method: "POST",
        body: JSON.stringify(result.data),
      });
      setJob({ ...created, version_id: created.version_id, approved: false, version: 1, created_at: new Date().toISOString() });
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Could not create the job.");
    } finally {
      setSaving(false);
    }
  }

  async function approveRequirements(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!job?.version_id) return;

    const form = new FormData(event.currentTarget);
    const criteria = String(form.get("criteria") ?? "")
      .split(/[\n,]/)
      .map((criterion) => criterion.trim())
      .filter(Boolean);
    if (criteria.length === 0) {
      setError("Enter at least one requirement, separated by a new line.");
      return;
    }

    setError("");
    setSaving(true);
    try {
      await apiRequest(`/job-versions/${job.version_id}/requirements`, {
        method: "PUT",
        body: JSON.stringify({
          criteria: criteria.map((canonical_key) => ({
            canonical_key,
            type: "skill",
            mandatory: false,
            weight: 100 / criteria.length,
            criteria_json: {},
          })),
        }),
      });
      await apiRequest(`/job-versions/${job.version_id}/approve`, { method: "POST" });
      setJob({ ...job, approved: true, status: "active" });
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Could not approve the requirements.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Jobs / New</div>
      <h1>Create job</h1>
      {!job && <form className="card card-pad grid" onSubmit={createJob}>
        {error && <div className="error-box" role="alert">{error}</div>}
        <div className="field">
          <label htmlFor="title">Job role / title</label>
          <input id="title" name="title" placeholder="Senior Data Analyst" required />
        </div>
        <div className="field">
          <label htmlFor="jd_text">Job description</label>
          <textarea id="jd_text" name="jd_text" placeholder="Paste the approved job description..." required minLength={20} />
        </div>
        <div className="action-row">
          <button className="button" type="submit" disabled={saving}>{saving ? "Saving..." : "Save job draft"}</button>
        </div>
      </form>
      }
      {job && (
        <form className="card card-pad grid" onSubmit={approveRequirements}>
          {error && <div className="error-box" role="alert">{error}</div>}
          {job.approved ? (
            <div className="status" role="status">Requirements approved. This job is ready for resume submissions.</div>
          ) : (
            <>
              <p>Job draft saved. Enter the exact skills and requirements from the job description to check against resumes. The app looks for explicit phrase evidence; missing phrases are marked unknown, not an automatic rejection. Every result requires human review.</p>
              <div className="field">
                <label htmlFor="criteria">Requirements</label>
                <textarea id="criteria" name="criteria" placeholder={"Python\nSQL\nData visualization"} required />
              </div>
              <div className="action-row">
                <button className="button" type="submit" disabled={saving}>{saving ? "Saving..." : "Save and approve requirements"}</button>
              </div>
            </>
          )}
        </form>
      )}
    </main>
  );
}
