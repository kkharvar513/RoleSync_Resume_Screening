"use client";

import { useState } from "react";

const sections = ["Overview", "Jobs", "Candidates", "Processing", "Model Lab", "Settings"] as const;
type DemoSection = (typeof sections)[number];

const jobs = [
  { title: "Software Engineer", department: "Engineering", status: "Active", candidates: 18 },
  { title: "Data Analyst", department: "Analytics", status: "Active", candidates: 14 },
  { title: "Product Designer", department: "Design", status: "Draft", candidates: 10 },
];

const candidates = [
  { name: "Sample Candidate 001", role: "Software Engineer", match: "Strong evidence", status: "Needs review" },
  { name: "Sample Candidate 002", role: "Data Analyst", match: "Some evidence", status: "Needs review" },
  { name: "Sample Candidate 003", role: "Product Designer", match: "Strong evidence", status: "Reviewed" },
];

function Overview() {
  return (
    <>
      <h1>Overview</h1>
      <div className="grid demo-stats">
        <StatCard label="Active jobs" value="2" />
        <StatCard label="Sample candidates" value="42" />
        <StatCard label="Awaiting review" value="8" />
        <StatCard label="Requirements approved" value="2 of 3" />
      </div>
      <div className="grid grid-2 demo-panels">
        <section className="card card-pad">
          <h2>Recent jobs</h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Job</th><th>Status</th><th>Candidates</th></tr></thead>
              <tbody>
                {jobs.slice(0, 2).map((job) => (
                  <tr key={job.title}><td>{job.title}</td><td>{job.status}</td><td>{job.candidates}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="card card-pad">
          <h2>Review queue</h2>
          <div className="grid">
            {candidates.slice(0, 2).map((candidate) => (
              <div className="demo-list-item" key={candidate.name}>
                <strong>{candidate.name}</strong>
                <span>{candidate.role} · {candidate.match}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
      <p className="demo-footnote">All figures and candidate records shown here are fictional examples.</p>
    </>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <section className="card card-pad demo-stat">
      <span className="demo-muted">{label}</span>
      <strong>{value}</strong>
    </section>
  );
}

function Jobs() {
  return (
    <>
      <h1>Jobs</h1>
      <section className="card card-pad">
        <h2>Example job openings</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Job</th><th>Department</th><th>Status</th><th>Sample candidates</th></tr></thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.title}><td>{job.title}</td><td>{job.department}</td><td>{job.status}</td><td>{job.candidates}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Candidates() {
  return (
    <>
      <h1>Candidates</h1>
      <section className="card card-pad">
        <h2>Example review list</h2>
        <p>Evidence summaries are illustrative only; a person must review all hiring decisions.</p>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Candidate</th><th>Job</th><th>Evidence summary</th><th>Review status</th></tr></thead>
            <tbody>
              {candidates.map((candidate) => (
                <tr key={candidate.name}>
                  <td>{candidate.name}</td><td>{candidate.role}</td><td>{candidate.match}</td><td>{candidate.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function SectionContent({ section }: { section: DemoSection }) {
  switch (section) {
    case "Overview":
      return <Overview />;
    case "Jobs":
      return <Jobs />;
    case "Candidates":
      return <Candidates />;
    case "Processing":
      return (
        <>
          <h1>Processing</h1>
          <section className="card card-pad">
            <h2>Example workflow</h2>
            <ol className="demo-steps">
              <li>Resume received</li>
              <li>Evidence matched against approved job requirements</li>
              <li>Human review required before any decision</li>
            </ol>
            <p>This public demo does not accept or process uploaded resumes.</p>
          </section>
        </>
      );
    case "Model Lab":
      return (
        <>
          <h1>Model Lab</h1>
          <section className="card card-pad">
            <h2>Evidence-first screening</h2>
            <p>RoleSync is designed to show evidence against job requirements, flag unknowns, and keep people responsible for hiring decisions.</p>
            <p>No model runs or candidate evaluations are performed in this demo.</p>
          </section>
        </>
      );
    case "Settings":
      return (
        <>
          <h1>Settings</h1>
          <section className="card card-pad">
            <h2>Read-only demo</h2>
            <p>Workspace settings and changes are disabled. The sample content is not connected to a real organization.</p>
          </section>
        </>
      );
  }
}

export default function DemoWorkspace() {
  const [activeSection, setActiveSection] = useState<DemoSection>("Overview");

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Demo navigation">
        <p className="brand">ROLESYNC</p>
        <nav className="nav">
          {sections.map((section) => (
            <button
              aria-current={activeSection === section ? "page" : undefined}
              key={section}
              onClick={() => setActiveSection(section)}
              type="button"
            >
              {section}
            </button>
          ))}
        </nav>
        <p className="demo-sidebar-note">Public demo · Read only</p>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <strong>Recruitment workspace</strong>
          <span className="status">DEMO · Sample data</span>
        </header>
        <nav className="demo-mobile-nav" aria-label="Demo navigation">
          {sections.map((section) => (
            <button
              aria-current={activeSection === section ? "page" : undefined}
              key={section}
              onClick={() => setActiveSection(section)}
              type="button"
            >
              {section}
            </button>
          ))}
        </nav>
        <main className="content">
          <div className="demo-banner" role="note">
            This is a read-only demo with fictional sample data. It does not connect to real resumes, organizations, Supabase, or the API.
          </div>
          <div className="breadcrumb">Demo workspace / {activeSection}</div>
          <SectionContent section={activeSection} />
        </main>
      </div>
    </div>
  );
}
