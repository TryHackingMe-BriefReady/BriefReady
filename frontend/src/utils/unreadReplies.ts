/**
 * Which client-link replies has the engineer already opened?
 * Stored in this browser only; it just drives the "new" badge on the Replies tab.
 */
const KEY = "briefready:readReplies";
const MAX_REMEMBERED = 500;

export function loadReadReplyIds(): Set<string> {
  try {
    const raw = window.localStorage.getItem(KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.filter((x): x is string => typeof x === "string"));
  } catch {
    return new Set();
  }
}

export function saveReadReplyIds(ids: Set<string>): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify([...ids].slice(-MAX_REMEMBERED)));
  } catch {
    /* storage unavailable (private mode): the badge simply resets on reload */
  }
}

/** How many waiting replies has the engineer not opened yet? */
export function unreadCount(
  pending: { id: string }[] | undefined,
  read: Set<string>
): number {
  return (pending ?? []).filter((p) => !read.has(p.id)).length;
}