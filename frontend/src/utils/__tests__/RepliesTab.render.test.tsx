import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { RepliesTab } from "../../components/RepliesTab";
import type { AnalysisResponse } from "../../types";
import { BAKERY_REPLY } from "./fixtures/bakeryReply";

const noop = async () => true;

function render(over: Partial<AnalysisResponse>, error: string | null = null): string {
  const analysis = { current_version: 1, replies: [], ...over } as unknown as AnalysisResponse;
  return renderToStaticMarkup(
    <RepliesTab
      analysis={analysis}
      submitting={false}
      error={error}
      onSubmit={noop}
      onClearError={() => undefined}
      onCopied={() => undefined}
    />
  );
}

describe("RepliesTab (rendered with a real backend response)", () => {
  const html = render({ current_version: 2, replies: [BAKERY_REPLY] });

  it("shows the locked baseline and the reply card", () => {
    expect(html).toContain("Original request \u00b7 locked");
    expect(html).toContain("Reply v2");
  });

  it("shows the scope diff summary chips and the readiness movement", () => {
    expect(html).toContain("open questions answered");
    expect(html).toContain("+1 new requirement added");
    expect(html).toContain("Possible scope growth");
    expect(html).toContain("Readiness:");
  });

  it("shows each answered question next to the client's verbatim sentence", () => {
    expect(html).toContain("Questions answered");
    expect(html).toContain("Resolved with verified quote");
    expect(html).toContain("Our budget is $3000.");
    expect(html).toContain("We would like to launch by 12 March.");
  });

  it("lists new items and the highlighted reply text", () => {
    expect(html).toContain("New or changed in this reply");
    expect(html).toContain("We also want a blog section.");
    expect(html).toContain("Show the reply with highlights");
  });
});

describe("RepliesTab states", () => {
  it("explains what to do when there are no replies yet", () => {
    const html = render({});
    expect(html).toContain("No replies yet");
    expect(html).toContain("Analyse client reply");
    expect(html).toContain("Use sample reply");
  });

  it("shows an error message accessibly", () => {
    const html = render({}, "Too many analyses from your connection");
    expect(html).toContain('role="alert"');
    expect(html).toContain("Too many analyses from your connection");
  });

  it("stops accepting replies at the limit", () => {
    const five = Array.from({ length: 5 }, (_, i) => ({
      ...BAKERY_REPLY,
      id: `r${i}`,
      version: i + 2,
    }));
    const html = render({ current_version: 6, replies: five });
    expect(html).toContain("already has 5 replies");
  });

  it("shows pending link-based replies with an Analyse button while keeping paste reply form", () => {
    const html = renderToStaticMarkup(
      <RepliesTab
        analysis={
          {
            current_version: 1,
            replies: [],
            pending_replies: [
              {
                id: "sub-1",
                share_token: "tok",
                answers: [
                  {
                    question_id: "q1",
                    question: "What is your budget?",
                    answer: "Our budget is $3000.",
                  },
                ],
                extra: "Also add a newsletter.",
                reply_text: "Our budget is $3000.\n\nAlso add a newsletter.",
                created_at: "2026-12-19T10:00:00Z",
              },
            ],
          } as unknown as AnalysisResponse
        }
        submitting={false}
        error={null}
        onSubmit={noop}
        onClearError={() => undefined}
        onCopied={() => undefined}
        onAnalysePending={async () => undefined}
      />
    );
    expect(html).toContain("Received from client link (1)");
    expect(html).toContain("Waiting to analyse");
    expect(html).toContain("Click to read");
    expect(html).toContain("Analyse");
    expect(html).toContain("Analyse client reply");
    expect(html).not.toContain("No replies yet");
  });
});