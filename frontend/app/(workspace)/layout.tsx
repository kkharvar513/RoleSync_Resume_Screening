import Link from "next/link";
import WorkspaceHeader from "./workspace-header";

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
        <WorkspaceHeader />
        {children}
      </div>
    </div>
  );
}
