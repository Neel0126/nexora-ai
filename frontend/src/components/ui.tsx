import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";
import { LoaderCircle } from "lucide-react";

/**
 * One set of buttons for the whole app, so every action looks and behaves the same.
 *
 * primary    the one main action of a panel (Analyze email, Add to my tasks, Connect)
 * secondary  a soft follow-up action (Added · View on Calendar)
 * quiet      an outlined side action (Disconnect, Review email, Close)
 * ghost      small utility actions inside content (Clear, Select all, Undo, Cancel)
 * danger     an action that removes something; `solid` is the final confirmation
 * text       a link-style action inside a sentence (Retry, Open the message)
 */
export type ButtonVariant = "primary" | "secondary" | "quiet" | "ghost" | "danger" | "text";
export type ButtonSize = "sm" | "md" | "lg";

type Look = {
  variant?: ButtonVariant;
  size?: ButtonSize;
  /** Stretch to the full width of its container. */
  block?: boolean;
  /** Filled red, for the last confirmation of a destructive action. */
  solid?: boolean;
  icon?: ReactNode;
  className?: string;
};

function classes({ variant = "quiet", size = "md", block, solid, className }: Look) {
  return ["btn", "btn-" + variant, variant !== "text" ? "btn-" + size : "", solid ? "btn-solid" : "", block ? "btn-block" : "", className]
    .filter(Boolean).join(" ");
}

export function Button({ variant, size, block, solid, icon, className, loading, children, disabled, type = "button", ...rest }:
  Look & { loading?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} className={classes({ variant, size, block, solid, className })}
      disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <LoaderCircle className="animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}

/** A link that looks like a button, for actions that leave the page (Google sign-in, Connect). */
export function ButtonLink({ variant, size, block, icon, className, children, ...rest }:
  Look & AnchorHTMLAttributes<HTMLAnchorElement>) {
  return (
    <a className={classes({ variant, size, block, className })} {...rest}>
      {icon}{children}
    </a>
  );
}

/** A square icon-only button. `label` is required: it is the accessible name and the tooltip. */
export function IconButton({ label, danger, className, children, type = "button", ...rest }:
  { label: string; danger?: boolean } & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "aria-label">) {
  return (
    <button type={type} aria-label={label} title={label}
      className={["icon-button", danger ? "icon-danger" : "", className].filter(Boolean).join(" ")} {...rest}>
      {children}
    </button>
  );
}
