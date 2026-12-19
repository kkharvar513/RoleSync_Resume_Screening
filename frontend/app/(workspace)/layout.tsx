import Link from "next/link";

const links = [
  ["Overview", "/overview"],
  ["Jobs", "/jobs"],
  ["Candidates", "/candidates"],
  ["Processing", "/processing"],
  ["Model Lab", "/model-lab"],
  ["Settings", "/settings"],
];

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <p className="brand">ROLESYNC</p>
        <nav className="nav">
          {links.map(([label, href]) => (
            <Link key={href} href={href}>{label}</Link>
          ))}
        </nav>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <button className="button secondary mobile-menu" type="button" aria-label="Open navigation">Menu</button>
          <strong>RoleSync Workspace</strong>
          <button className="button secondary" type="button">User menu</button>
        </header>
        {children}
      </div>
    </div>
  );
}
