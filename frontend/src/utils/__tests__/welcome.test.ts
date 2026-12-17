import { beforeEach, describe, expect, it, vi } from "vitest";
import { markWelcomeSeen, shouldShowWelcome } from "../../welcome";

function fakeStorage() {
  const data = new Map<string, string>();
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
    clear: () => data.clear(),
  };
}

let local = fakeStorage();
let session = fakeStorage();
const location = { hash: "" };

beforeEach(() => {
  local = fakeStorage();
  session = fakeStorage();
  location.hash = "";
  vi.stubGlobal("window", { localStorage: local, sessionStorage: session, location });
});

describe("welcome page gating", () => {
  it("shows once, then never again", () => {
    expect(shouldShowWelcome()).toBe(true);
    markWelcomeSeen();
    expect(shouldShowWelcome()).toBe(false);
  });

  it("skips returning users: signed in, saved work or a deep link", () => {
    local.setItem("briefready:token", "t");
    expect(shouldShowWelcome()).toBe(false);
    local.clear();
    session.setItem("briefready:lastAnalysisId", "x");
    expect(shouldShowWelcome()).toBe(false);
    session.clear();
    location.hash = "#a=123";
    expect(shouldShowWelcome()).toBe(false);
  });
});
