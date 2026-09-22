"use client";

import { useEffect, useState } from "react";
import { getHealth, type HealthResponse } from "@/services/api";

export function useHealth(pollMs = 15000) {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function fetchOnce() {
      try {
        setLoading(true);
        const h = await getHealth();
        if (!cancelled) {
          setData(h);
          setError(null);
        }
      } catch (e: unknown) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchOnce();
    const id = setInterval(fetchOnce, pollMs);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [pollMs]);

  return { data, error, loading };
}
