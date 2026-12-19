import { useEffect, useRef } from "react";
import { segmentBody } from "../services/highlight";

/** An opened message, read-only. The sentence a task came from is highlighted. */
export function MailReader({ body, sentence }: { body: string; sentence: string | null }) {
  const mark = useRef<HTMLElement>(null);
  useEffect(() => {
    mark.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [sentence]);
  return (
    <div className="mail-reader" tabIndex={0} role="document" aria-label="Email content (read-only)">
      {segmentBody(body, sentence).map((part, i) =>
        part.mark
          ? <mark key={i} ref={mark} className="source-mark">{part.text}</mark>
          : <span key={i}>{part.text}</span>)}
    </div>
  );
}
