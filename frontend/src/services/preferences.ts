/** The user's choice to let an external model (Gemini) read emails. Off unless they turn it on.
 *  Kept per account in this browser only, never sent anywhere except as the per-request consent flag. */

const key = (userId: string) => "nexora.externalAi." + userId;

export function getExternalAiConsent(userId: string | undefined): boolean {
  if (!userId) return false;
  try {
    return globalThis.localStorage?.getItem(key(userId)) === "yes";
  } catch {
    return false;
  }
}

export function setExternalAiConsent(userId: string, allowed: boolean): void {
  try {
    if (allowed) globalThis.localStorage?.setItem(key(userId), "yes");
    else globalThis.localStorage?.removeItem(key(userId));
  } catch {
    // Storage can be blocked. The choice then simply stays off.
  }
}
