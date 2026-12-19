import Link from "next/link";

export default function JobsPage() {
  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Jobs</div>
      <div className="action-row" style={{ justifyContent: "space-between", marginBottom: 24 }}>
        <h1 style={{ margin: 0 }}>Jobs</h1>
        <Link className="button" href="/jobs/new">Create job</Link>
      </div>
      <section className="card card-pad">
        <div className="empty">
          <h2>No jobs created</h2>
          <p>Create a job and approve versioned requirements before screening resumes.</p>
          <Link className="button" href="/jobs/new">Create your first job</Link>
        </div>
      </section>
    </main>
  );
}
