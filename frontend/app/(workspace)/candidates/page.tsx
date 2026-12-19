"use client";

import { useCallback, useEffect, useState } from "react";
import {
  apiRequest,
  type Candidate,
  type Job,
  type ResumeUploadResponse,
  type ScreenResult,
} from "@/lib/api";

export default function CandidatesPage() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [results, setResults] = useState<Record<string, ScreenResult>>({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploadResult, setUploadResult] = useState<ResumeUploadResponse | null>(null);

  const loadWorkspace = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      const [candidateRows, jobRows] = await Promise.all([
        apiRequest<Candidate[]>("/candidates"),
        apiRequest<Job[]>("/jobs"),
      ]);
      setCandidates(candidateRows);
      setJobs(jobRows);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load candidates.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  async function uploadResumes(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSaving(true);
    const formElement = event.currentTarget;
    try {
      const result = await apiRequest<ResumeUploadResponse>("/resumes/upload", {
        method: "POST",
        body: new FormData(formElement),
      });
      setUploadResult(result);
      formElement.reset();
      await loadWorkspace();
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Could not upload the selected resumes.");
    } finally {
      setSaving(false);
    }
  }

  async function screenCandidate(candidate: Candidate) {
    setError("");
    setSaving(true);
    try {
      const result = await apiRequest<ScreenResult>(
        `/job-versions/${candidate.job_version_id}/screen/${candidate.candidate_id}`,
        { method: "POST" },
      );
      setResults((current) => ({ ...current, [candidate.candidate_id]: result }));
    } catch (screenError) {
      setError(screenError instanceof Error ? screenError.message : "Could not screen the candidate.");
    } finally {
      setSaving(false);
    }
  }

  async function saveReview(candidate: Candidate, decision: "confirmed" | "needs_correction") {
    setError("");
    setSaving(true);
    try {
      await apiRequest(`/candidates/${candidate.candidate_id}/reviews`, {
        method: "POST",
        body: JSON.stringify({ decision, corrections: {}, reviewer_note: "" }),
      });
      await loadWorkspace();
    } catch (reviewError) {
      setError(reviewError instanceof Error ? reviewError.message : "Could not save the review.");
    } finally {
      setSaving(false);
    }
  }

  const approvedJobs = jobs.filter((job) => job.approved && job.version_id);
  const jobNames = new Map(approvedJobs.map((job) => [job.version_id, job.title]));

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Candidates</div>
      <h1>Candidates</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      {approvedJobs.length > 0 && (
        <form className="card card-pad grid" onSubmit={uploadResumes} style={{ marginBottom: 24 }}>
          <h2>Upload resumes</h2>
          <p>Upload up to 10 PDF, DOCX, PPTX, TXT, PNG, JPG, or TIFF files (10 MB each, 30 MB total). The app checks explicit phrases from the approved job requirements, shows evidence for human review, and does not make hiring decisions. Extracted text and filenames are saved; original file bytes are not retained.</p>
          <div className="field">
            <label htmlFor="job_version_id">Approved job</label>
            <select id="job_version_id" name="job_version_id" required defaultValue={approvedJobs[0]?.version_id ?? ""}>
              {approvedJobs.map((job) => (
                <option key={job.version_id} value={job.version_id ?? ""}>{job.title}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="files">Resume files</label>
            <input
              id="files"
              name="files"
              type="file"
              accept=".pdf,.docx,.pptx,.txt,.png,.jpg,.jpeg,.tif,.tiff"
              multiple
              required
            />
          </div>
          <div><button className="button" type="submit" disabled={saving}>{saving ? "Uploading and extracting..." : "Upload and extract text"}</button></div>
        </form>
      )}
      {uploadResult && (
        <section className="card card-pad grid" style={{ marginBottom: 24 }} aria-live="polite">
          <h2>Upload results</h2>
          {uploadResult.accepted.map((item) => (
            <div className="status" key={item.candidate_id}>
              {item.filename}: text extracted and ready for human review
              {item.warning ? ` — ${item.warning}` : ""}
            </div>
          ))}
          {uploadResult.rejected.map((item, index) => (
            <div className="error-box" key={`${item.filename}-${item.code}-${index}`} role="alert">
              {item.filename}: {item.message}
            </div>
          ))}
          {uploadResult.accepted.length === 0 && uploadResult.rejected.length === 0 && (
            <p>No files were processed.</p>
          )}
        </section>
      )}
      {!loading && approvedJobs.length === 0 && (
        <section className="card card-pad" style={{ marginBottom: 24 }}>
          <p>Create a job and approve its requirements before submitting resumes.</p>
        </section>
      )}
      {loading ? (
        <section className="card card-pad" aria-live="polite">Loading candidates...</section>
      ) : candidates.length === 0 ? (
        <section className="card card-pad">
          <div className="empty">
            <h2>No candidates in the organization</h2>
            <p>Candidate evidence remains subject to explicit human review.</p>
          </div>
        </section>
      ) : (
        <div className="grid">
          {candidates.map((candidate) => {
            const result = results[candidate.candidate_id];
            return (
              <section className="card card-pad grid" key={candidate.candidate_id}>
                <div className="action-row" style={{ justifyContent: "space-between" }}>
                  <div>
                    <h2 style={{ marginBottom: 4 }}>{candidate.filename}</h2>
                    <span>
                      {jobNames.get(candidate.job_version_id) ?? "Job"} · {candidate.status}
                      {candidate.parser === "pdf_ocr" || candidate.parser === "image_ocr" ? " · OCR text; verify against original" : ""}
                    </span>
                  </div>
                  <button
                    className="button secondary"
                    type="button"
                    onClick={() => void screenCandidate(candidate)}
                    disabled={saving || candidate.status === "reviewed"}
                  >
                    {result ? "Refresh evidence" : "Check evidence"}
                  </button>
                </div>
                {result && (
                  <>
                    <p>Evidence coverage: {result.score}% — informational only; not a hiring recommendation.</p>
                    <div className="table-wrap">
                      <table>
                        <thead><tr><th>Requirement</th><th>Evidence status</th><th>Excerpt</th><th>Source</th></tr></thead>
                        <tbody>
                          {result.evidence.map((item) => (
                            <tr key={item.criterion}>
                              <td>{item.criterion}</td>
                              <td>{item.status}</td>
                              <td>{item.evidence}</td>
                              <td>{item.source}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {candidate.status !== "reviewed" && (
                      <div className="action-row">
                        <button className="button" type="button" onClick={() => void saveReview(candidate, "confirmed")} disabled={saving}>Confirm human review</button>
                        <button className="button secondary" type="button" onClick={() => void saveReview(candidate, "needs_correction")} disabled={saving}>Needs correction</button>
                      </div>
                    )}
                  </>
                )}
              </section>
            );
          })}
        </div>
      )}
    </main>
  );
}
