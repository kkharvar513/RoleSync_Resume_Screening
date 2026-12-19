"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { clearActiveTenantId } from "@/lib/api";
import { getSupabaseClient } from "@/lib/supabase";

export default function WorkspaceHeader() {
  const [error, setError] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const router = useRouter();

  async function signOut() {
    setError("");
    setSigningOut(true);
    const supabase = getSupabaseClient();
    if (!supabase) {
      setError("Supabase is not configured.");
      setSigningOut(false);
      return;
    }

    try {
      const { error: signOutError } = await supabase.auth.signOut();
      if (signOutError) {
        setError(signOutError.message);
        return;
      }
      clearActiveTenantId();
      router.replace("/login");
    } catch (signOutError) {
      setError(signOutError instanceof Error ? signOutError.message : "Could not sign out.");
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <>
      <header className="topbar">
        <button className="button secondary mobile-menu" type="button" aria-label="Open navigation">Menu</button>
        <strong>RoleSync Workspace</strong>
        <button className="button secondary" type="button" onClick={() => void signOut()} disabled={signingOut}>
          {signingOut ? "Signing out..." : "Sign out"}
        </button>
      </header>
      {error && <div className="error-box" role="alert">{error}</div>}
    </>
  );
}
