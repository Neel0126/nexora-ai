import { useEffect, useRef, useState } from "react";
import { apiClient } from "../services/api";
import type { EmailReview } from "../types";

export function useEmailReview(example: string) {
  const [review, setReview] = useState<EmailReview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pending = useRef<AbortController | null>(null);

  function reset() {
    pending.current?.abort();
    setLoading(false);
    setReview(null);
    setError(null);
  }

  async function analyze(body: string) {
    reset();
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    try {
      const result = await apiClient.reviewEmail(body, controller.signal);
      if (!controller.signal.aborted) setReview(result);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Review failed. Try again.");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    void analyze(example);
    return () => pending.current?.abort();
  }, [example]);

  return { review, loading, error, analyze, reset };
}
