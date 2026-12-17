const STORAGE_KEY = "briefready:ownerKey";
let memoryKey = "";

/** Random guest key for this tab only: closing the tab ends guest history. */
export function ownerKey(): string {
  try {
    memoryKey = window.sessionStorage.getItem(STORAGE_KEY) ?? memoryKey;
  } catch {
    // storage unavailable: the key lasts until the page reloads
  }
  if (!memoryKey) {
    const bytes = window.crypto.getRandomValues(new Uint8Array(32));
    memoryKey = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    try {
      window.sessionStorage.setItem(STORAGE_KEY, memoryKey);
    } catch {
      // ignore
    }
  }
  return memoryKey;
}

export function resetOwnerKey() {
  memoryKey = "";
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
    window.sessionStorage.removeItem("briefready:lastAnalysisId");
  } catch {
    // ignore
  }
}
