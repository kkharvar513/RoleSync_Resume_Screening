"use client";

import { useState } from "react";
import { z } from "zod";

const jobSchema = z.object({
  title: z.string().trim().min(2, "Enter a job title"),
  jd_text: z.string().trim().min(20, "Enter at least 20 characters of job description"),
});

export default function NewJobPage() {
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(false);
    const form = new FormData(event.currentTarget);
    const result = jobSchema.safeParse({
      title: form.get("title"),
      jd_text: form.get("jd_text"),
    });
    if (!result.success) {
      setError(result.error.issues[0]?.message ?? "Invalid job details");
      return;
    }
    setError("");
    setSubmitted(true);
  }

  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Jobs / New</div>
      <h1>Create job</h1>
      <form className="card card-pad grid" onSubmit={submit}>
        {error && <div className="error-box" role="alert">{error}</div>}
        {submitted && <div className="status">Draft created locally. API integration is not yet connected.</div>}
        <div className="field">
          <label htmlFor="title">Job title</label>
          <input id="title" name="title" placeholder="Senior Data Analyst" />
        </div>
        <div className="field">
          <label htmlFor="jd_text">Job description</label>
          <textarea id="jd_text" name="jd_text" placeholder="Paste the approved job description..." />
        </div>
        <div className="action-row">
          <button className="button" type="submit">Save draft</button>
          <button className="button secondary" type="button">Approve requirements</button>
        </div>
      </form>
    </main>
  );
}
