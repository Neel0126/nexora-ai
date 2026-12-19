import { Check, Inbox } from "lucide-react";
import { formatReceived, senderName } from "../services/dates";
import type { InboxSummary } from "../types";

/** The left column of Email review: a mail-style list. Choosing a message opens it on the right. */
export function InboxList({ items, label, selectedId, disabled, onSelect, addedCounts }: {
  items: InboxSummary[];
  /** "Gmail inbox" or "Sample inbox". */
  label: string;
  selectedId: string | null;
  disabled: boolean;
  onSelect: (id: string) => void;
  /** Message id to how many of its suggested tasks were added. */
  addedCounts: Map<string, number>;
}) {
  return (
    <aside className="panel inbox-panel" aria-label={label}>
      <div className="inbox-head">
        <h2 className="heading"><span className="tile"><Inbox /></span>{label}</h2>
      </div>
      {items.length === 0 ? (
        <p className="inbox-empty">No messages to show. Use Paste email on the right to review one yourself.</p>
      ) : (
        <ul className="inbox-list">
          {items.map(item => (
            <li key={item.id}>
              <button type="button" className="inbox-item" disabled={disabled}
                aria-current={item.id === selectedId ? "true" : undefined} onClick={() => onSelect(item.id)}>
                <span className="inbox-row">
                  <span className="inbox-sender">{senderName(item.sender)}</span>
                  <time className="inbox-time" dateTime={item.received_at}>{formatReceived(item.received_at)}</time>
                </span>
                <span className="inbox-subject">{item.subject}</span>
                <span className="inbox-snippet">{item.snippet}</span>
                {(addedCounts.get(item.id) ?? 0) > 0 && (
                  <span className="inbox-added"><Check size={12} strokeWidth={3} /> {addedCounts.get(item.id)} {addedCounts.get(item.id) === 1 ? "task" : "tasks"} added</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
