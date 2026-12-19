/** Plain messages for the error codes the Google callback leaves in the URL. */
export const AUTH_ERRORS: Record<string, string> = {
  access_denied: "Google sign-in was cancelled.",
  not_allowed: "This Google account is not on the approved test list.",
  unverified_email: "Google could not verify that email address.",
  invalid_state: "The sign-in expired. Try again.",
  invalid_token: "Google sign-in could not be verified. Try again.",
  token_exchange_failed: "Google sign-in failed. Try again.",
  not_configured: "Google sign-in is not set up on this server yet.",
  gmail_not_configured: "Gmail connection is not set up on this server yet.",
  gmail_wrong_account: "That Google account is not the one you are signed in with. Gmail was not connected.",
  gmail_scope_missing: "Gmail read-only permission was not granted, so Gmail was not connected.",
  gmail_no_refresh: "Google did not return long-term access. Try Connect Gmail again.",
  calendar_not_configured: "Calendar connection is not set up on this server yet.",
  calendar_wrong_account: "That Google account is not the one you are signed in with. Calendar was not connected.",
  calendar_scope_missing: "Calendar read-only permission was not granted, so Calendar was not connected.",
  calendar_no_refresh: "Google did not return long-term access. Try Connect Calendar again.",
};
