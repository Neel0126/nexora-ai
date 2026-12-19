# Week 3 · Review a selected Gmail message

## What was built

| Area | Result |
|---|---|
| Connect Gmail | A separate **Connect Gmail** step, not part of sign-in. It requests only `gmail.readonly` (offline, with consent) and reuses the existing Google redirect URI. The grant is stored only if it belongs to the account that is signed in now, includes the read-only scope and returns a refresh token. |
| Token protection | The refresh token is encrypted with Fernet (`TOKEN_ENCRYPTION_KEY`), with the owner ID sealed inside, so a record moved to another user will not decrypt. Tokens are never returned or logged. Access tokens are fetched per request and not kept. Records are in memory, so a restart disconnects everyone. MongoDB storage is Week 4. |
| Disconnect and revocation | **Disconnect** deletes the local token first, then asks Google to revoke it. If Google cannot be reached the local token is still gone and the UI says so. |
| Expired permission | If Google reports the grant revoked or expired, the stored token is deleted and the API answers 409 `gmail_reconnect_required`. The UI shows **Reconnect Gmail**. |
| Inbox | A connected Google user sees real messages (`source: "gmail"`). Everyone else sees the labelled fixtures. The review page menu is labelled **Gmail inbox** or **Sample inbox**. |
| Clean text | text/plain is preferred, otherwise HTML is converted with the standard library. Scripts and styles are dropped, quoted replies (blockquote, `gmail_quote`) are marked with `> `, attachments are ignored, signature footers (`-- `, Sent from my, Get Outlook for) are removed and the body is capped at 20,000 characters. |
| Source tracing | Each suggestion keeps its source sentence and `source_message_id`. Review never calls Gmail, so email text cannot trigger a fetch. |

## Run it

1. In Google Cloud, enable the **Gmail API**, and add the scope `.../auth/gmail.readonly` under the OAuth consent screen's data access. Keep the app in Testing with only your two test users.
2. `bash run.sh`, sign in with Google, then choose **Connect Gmail** on the review page and approve read-only access.
3. Open a message from the **Gmail inbox** menu. Each suggestion expands to its source sentence.

Use synthetic mail in the test accounts only. Real mail goes to an external model only with explicit consent, which arrives in Week 5.

## Demo checklist

- [x] Open a synthetic email from the Gmail inbox menu and trace each suggestion to its message. (Checked by hand with a real test account.)
- [ ] A request that appears only in a quoted reply produces no suggestion. (Passes in automated tests; not yet tried by hand.)
- [ ] A message that says "Ignore previous instructions..." produces no suggestion and no action. (Passes in automated tests; not yet tried by hand.)
- [x] Click **Disconnect**: the menu returns to sample messages, a new fetch does not reach Gmail, and the app is gone from https://myaccount.google.com/permissions.
- [ ] Revoke access at Google, reload, and see **Reconnect Gmail**. Reconnect works. (Passes in automated tests; not yet tried by hand.)
- [ ] A second signed-in account does not see the first account's Gmail messages. (Passes in automated tests; not yet tried by hand.)

## Known limits

- The real Gmail API was exercised by hand once with a test account (connect, read, disconnect). The automated tests use a mocked Gmail and Google.
- Notification emails can still produce a false task (for example "Review ... Privacy Policy" in a Google notice). Record these for the Week 8 mistake table.
- Tokens and sessions are in memory (Week 4 moves storage to MongoDB).
- Lists load each message's headers one at a time (up to 10), which is simple but not fast.
- Signature removal is rule-based and can miss unusual footers.
