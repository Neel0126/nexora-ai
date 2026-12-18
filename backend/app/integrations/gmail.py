"""Gmail read-only client placeholder."""


class GmailClient:
    """Placeholder read-only Gmail client (write/send scopes remain disabled)."""

    def list_recent_messages(self, max_results: int = 10) -> list[dict[str, str]]:
        raise NotImplementedError("Connect Google OAuth before fetching Gmail messages.")
