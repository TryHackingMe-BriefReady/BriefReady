const STORAGE_KEY = "briefready:ownerKey";
let memoryKey = "";

/** Random per-browser key that makes this browser's analyses private. */
export function ownerKey(): string {
  try {
    memoryKey = window.localStorage.getItem(STORAGE_KEY) ?? memoryKey;
  } catch {
    // storage unavailable: the key lasts until the tab is closed
  }
  if (!memoryKey) {
    const bytes = window.crypto.getRandomValues(new Uint8Array(32));
    memoryKey = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    try {
      window.localStorage.setItem(STORAGE_KEY, memoryKey);
    } catch {
      // ignore
    }
  }
  return memoryKey;
}
