export default function OverviewPage() {
  return (
    <main className="content">
      <div className="breadcrumb">Workspace / Overview</div>
      <h1>Overview</h1>
      <div className="grid grid-2">
        <section className="card card-pad">
          <h2>Active jobs</h2>
          <div className="empty">No active jobs yet. <a href="/jobs/new">Create a job</a>.</div>
        </section>
        <section className="card card-pad">
          <h2>Pending reviews</h2>
          <div className="empty">No extraction reviews are pending.</div>
        </section>
      </div>
    </main>
  );
}
