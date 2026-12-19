"use client";

import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";

type ProcessingStatus = {
  active: { job_id: string; status: string }[];
  completed: { candidate_id: string; status: string }[];
};

export default function ProcessingPage() {
  const [processing, setProcessing] = useState<ProcessingStatus | null>(null);
  const [error, setError] = useState("");

  const loadProcessing = useCallback(async () => {
    setError("");
    try {
      setProcessing(await apiRequest<ProcessingStatus>("/processing"));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load processing status.");
    }
  }, []);

  useEffect(() => {
    void loadProcessing();
  }, [loadProcessing]);

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Processing</div>
      <h1>Processing</h1>
      {error && <div className="error-box" role="alert">{error}</div>}
      <section className="card card-pad">
        {!processing ? (
          <p aria-live="polite">Loading processing status...</p>
        ) : (
          <div className="grid">
            <h2>Current processing</h2>
            <p>Resume text is currently handled synchronously; no background extraction worker is configured.</p>
            {processing.active.length === 0 && processing.completed.length === 0 ? (
              <div className="empty">No candidate processing records yet.</div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Candidate</th><th>Status</th></tr></thead>
                  <tbody>
                    {processing.active.map((item) => (
                      <tr key={item.job_id}><td>Processing task</td><td>{item.status}</td></tr>
                    ))}
                    {processing.completed.map((item) => (
                      <tr key={item.candidate_id}><td>{item.candidate_id}</td><td>{item.status}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
