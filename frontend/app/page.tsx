"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getSupabaseClient } from "@/lib/supabase";

export default function HomePage() {
  const router = useRouter();
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const supabase = getSupabaseClient();
    if (!supabase) {
      router.replace("/login");
      return () => {
        active = false;
      };
    }

    void supabase.auth.getSession().then(({ data, error: sessionError }) => {
      if (!active) return;
      if (sessionError) {
        setError(`Could not check your sign-in session: ${sessionError.message}`);
        return;
      }
      router.replace(data.session ? "/overview" : "/login");
    }).catch((sessionError: unknown) => {
      if (active) {
        setError(sessionError instanceof Error ? sessionError.message : "Could not check your sign-in session.");
      }
    });

    return () => {
      active = false;
    };
  }, [router]);

  return (
    <main className="content">
      {error ? <div className="error-box" role="alert">{error}</div> : <p>Opening your workspace...</p>}
    </main>
  );
}
