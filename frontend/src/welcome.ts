import { getToken } from "./token";

const SEEN_KEY = "briefready:welcomeSeen";

function read(storage: () => Storage): boolean {
  try {
    return storage().getItem(SEEN_KEY) === "1";
  } catch {
    return false;
  }
}

/** First visit only: not seen before, not signed in, and not reopening saved work. */
export function shouldShowWelcome(): boolean {
  if (read(() => window.localStorage) || read(() => window.sessionStorage)) return false;
  if (getToken() || window.location.hash.length > 1) return false;
  try {
    if (window.sessionStorage.getItem("briefready:lastAnalysisId")) return false;
  } catch {
    // storage unavailable: treat as a first visit
  }
  return true;
}

export function markWelcomeSeen() {
  for (const storage of [() => window.localStorage, () => window.sessionStorage]) {
    try {
      storage().setItem(SEEN_KEY, "1");
    } catch {
      // if one store is blocked the other still remembers
    }
  }
}
