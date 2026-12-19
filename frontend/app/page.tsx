import Link from "next/link";

export default function HomePage() {
  return (
    <main className="content" style={{ maxWidth: 720, marginTop: 64 }}>
      <section className="card card-pad">
        <h1>Welcome to RoleSync</h1>
        <p>Review resume evidence against approved job requirements, with people responsible for every hiring decision.</p>
        <Link className="button" href="/login">Sign in</Link>
      </section>
    </main>
  );
}
