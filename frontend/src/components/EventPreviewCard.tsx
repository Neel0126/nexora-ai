import { CalendarDays } from "lucide-react";
import { eventWhen } from "../services/insights";
import type { EventPreview } from "../types";

/** What the email says about a meeting. It is a preview: nothing is added to any calendar. */
export function EventPreviewCard({ event }: { event: EventPreview }) {
  return (
    <section className="info-card" aria-label="Event in this email">
      <h3><CalendarDays size={16} /> {event.title}</h3>
      <dl>
        <dt>When</dt><dd>{eventWhen(event)}</dd>
        <dt>Where</dt><dd>{event.location ?? <span className="text-muted">Not stated</span>}</dd>
        <dt>Who</dt><dd>{event.participants.length ? event.participants.join(", ") : <span className="text-muted">Not stated</span>}</dd>
      </dl>
      <blockquote className="text-muted mt-3 whitespace-pre-wrap">“{event.source_sentence}”</blockquote>
      <p className="text-xs text-muted mt-2">Preview only. Nothing was added to your calendar.</p>
    </section>
  );
}
