"use client";

import { useState } from "react";
import { getSupabaseClient } from "@/lib/supabase";

export default function LoginPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");

    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const supabase = getSupabaseClient();
    if (!supabase) {
      setError("Supabase is not configured. Add the public URL and anon key to continue.");
      return;
    }

    const { error: signInError } = await supabase.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/overview` },
    });
    if (signInError) {
      setError(signInError.message);
      return;
    }
    setMessage("Check your email for a secure sign-in link.");
  }

  return (
    <main className="content" style={{ maxWidth: 480, marginTop: 64 }}>
      <section className="card card-pad">
        <h1>Sign in to RoleSync</h1>
        {message && <div className="status" role="status">{message}</div>}
        {error && <div className="error-box" role="alert">{error}</div>}
        <form className="grid" onSubmit={submit}>
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" name="email" type="email" autoComplete="email" required />
          </div>
          <button className="button" type="submit">Continue with magic link</button>
        </form>
      </section>
    </main>
  );
}
