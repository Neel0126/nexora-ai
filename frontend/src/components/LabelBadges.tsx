import { CATEGORIES, URGENCIES, categoryLabel, urgencyLabel } from "../services/insights";
import type { Category, Urgency } from "../types";

/** Category and urgency as two small menus that look like badges. The person can change either one. */
export function LabelBadges({ title, category = "uncertain", urgency = "uncertain", disabled, onChange }: {
  title: string;
  category?: Category;
  urgency?: Urgency;
  disabled?: boolean;
  onChange: (change: { category?: Category; urgency?: Urgency }) => void;
}) {
  return (
    <span className="badge-row">
      <select className={"badge-select badge-cat-" + category} aria-label={"Category of " + title} value={category}
        disabled={disabled} onChange={event => onChange({ category: event.target.value as Category })}>
        {CATEGORIES.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
      </select>
      <select className={"badge-select badge-urg-" + urgency} aria-label={"Urgency of " + title} value={urgency}
        disabled={disabled} onChange={event => onChange({ urgency: event.target.value as Urgency })}>
        {URGENCIES.map(u => <option key={u.value} value={u.value}>{u.label}</option>)}
      </select>
    </span>
  );
}

/** The same labels as plain text, for places that cannot be edited. */
export function labelSummary(category?: Category, urgency?: Urgency): string {
  return `${categoryLabel(category)}, ${urgencyLabel(urgency)}`;
}
