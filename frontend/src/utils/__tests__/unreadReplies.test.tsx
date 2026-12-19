import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import { RepliesTab } from "../../components/RepliesTab";
import type { AnalysisResponse } from "../../types";
import { loadReadReplyIds, saveReadReplyIds, unreadCount } from "../unreadReplies";

const store: Record<string, string> = {};
beforeEach(() => {
  for (const k of Object.keys(store)) delete store[k];
  (globalThis as unknown as { window: unknown }).window = {
    localStorage: {
      getItem: (k: string) => store[k] ?? null,
      setItem: (k: string, v: string) => {
        store[k] = v;
      },
    },
  };
});

describe("unread client-link replies", () => {
  it("counts only replies that have not been opened", () => {
    const pending = [{ id: "a" }, { id: "b" }, { id: "c" }];
    expect(unreadCount(pending, new Set())).toBe(3);
    expect(unreadCount(pending, new Set(["b"]))).toBe(2);
    expect(unreadCount(pending, new Set(["a", "b", "c"]))).toBe(0);
    expect(unreadCount(undefined, new Set())).toBe(0);
  });

  it("remembers opened replies in this browser", () => {
    saveReadReplyIds(new Set(["a", "b"]));
    expect([...loadReadReplyIds()].sort()).toEqual(["a", "b"]);
  });

  it("copes with damaged stored data", () => {
    store["briefready:readReplies"] = "{not json";
    expect(loadReadReplyIds().size).toBe(0);
    store["briefready:readReplies"] = JSON.stringify({ a: 1 });
    expect(loadReadReplyIds().size).toBe(0);
  });
});

describe("Replies tab new-reply markers", () => {
  const analysis = {
    current_version: 1,
    replies: [],
    pending_replies: [
      { id: "s1", share_token: "t", answers: [], extra: "", reply_text: "x", created_at: "2026-12-19T10:00:00Z" },
      { id: "s2", share_token: "t", answers: [], extra: "", reply_text: "y", created_at: "2026-12-19T10:05:00Z" },
    ],
  } as unknown as AnalysisResponse;

  const html = (read: string[]) =>
    renderToStaticMarkup(
      <RepliesTab
        analysis={analysis}
        submitting={false}
        error={null}
        onSubmit={async () => true}
        onClearError={() => undefined}
        onCopied={() => undefined}
        readReplyIds={new Set(read)}
        onReadPending={() => undefined}
      />
    );

  it("marks unopened replies as New and counts them in the heading", () => {
    const out = html([]);
    expect(out).toContain("2 new");
    expect(out.match(/>New</g)?.length).toBe(2);
  });

  it("drops the marker once a reply has been opened", () => {
    const out = html(["s1"]);
    expect(out).toContain("1 new");
    expect(out.match(/>New</g)?.length).toBe(1);
  });

  it("shows no marker when everything has been read", () => {
    const out = html(["s1", "s2"]);
    expect(out).not.toMatch(/\d+ new/);
    expect(out).not.toContain(">New<");
    expect(out).toContain("Received from client link (2)");
  });
});
