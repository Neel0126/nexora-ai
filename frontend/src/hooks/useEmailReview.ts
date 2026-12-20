import { useEffect, useRef, useState } from "react";
import { apiClient } from "../services/api";
import type { EmailReview } from "../types";

/** consent() is read at call time, so the Settings choice applies to the next review. */
export function useEmailReview(example: string, consent: () => boolean = () => false) {
  const [review, setReview] = useState<EmailReview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pending = useRef<AbortController | null>(null);

  function reset() {
    pending.current?.abort();
    pending.current = null;
    setLoading(false);
    setReview(null);
    setError(null);
  }

  async function analyze(body: string, messageId?: string, sourceType?: "email", receivedAt?: string,
    sender?: string, subject?: string) {
    if (pending.current || !body.trim() || Array.from(body).length > 20000) return;
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setError(null);
    try {
      const result = await apiClient.reviewEmail(body, controller.signal, messageId, sourceType,
        { receivedAt, externalConsent: consent(), sender, subject });
      if (!controller.signal.aborted) setReview(result);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Review failed. Try again.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        setLoading(false);
      }
    }
  }

  useEffect(() => {
    void analyze(example);
    return () => {
      pending.current?.abort();
      pending.current = null;
    };
  }, [example]);

  return { review, loading, error, analyze, reset };
}
