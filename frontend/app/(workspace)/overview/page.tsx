"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { apiRequest, type Candidate, type Job } from "@/lib/api";

export default function OverviewPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadOverview = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      const [jobRows, candidateRows] = await Promise.all([
        apiRequest<Job[]>("/jobs"),
        apiRequest<Candidate[]>("/candidates"),
      ]);
      setJobs(jobRows);
      setCandidates(candidateRows);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load the workspace overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const pendingReviews = candidates.filter((candidate) => candidate.status === "needs_review").length;

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Overview</div>
      <h1>Overview</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      <div className="grid grid-2">
        <section className="card card-pad">
          <h2>Jobs</h2>
          {loading ? <p>Loading...</p> : jobs.length === 0 ? (
            <div className="empty">No jobs yet. <Link href="/jobs/new">Create a job</Link>.</div>
          ) : (
            <div className="grid">
              <p>{jobs.filter((job) => job.status === "active").length} active · {jobs.length} total</p>
              <Link href="/jobs">View jobs</Link>
            </div>
          )}
        </section>
        <section className="card card-pad">
          <h2>Pending reviews</h2>
          {loading ? <p>Loading...</p> : (
            <div className="grid">
              <p>{pendingReviews} candidate{pendingReviews === 1 ? "" : "s"} need human review.</p>
              <Link href="/candidates">Review candidates</Link>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
