/** An opened message, read-only. */
export function MailReader({ body }: { body: string }) {
  return (
    <div className="mail-reader" tabIndex={0} role="document" aria-label="Email content (read-only)">
      {body}
    </div>
  );
}
