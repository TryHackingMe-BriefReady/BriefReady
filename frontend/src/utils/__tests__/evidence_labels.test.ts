import { describe, expect, it } from "vitest";
import { evidenceFlagLabel } from "../../components/StatusBadges";

describe("evidenceFlagLabel", () => {
  it("names the ungrounded word", () => {
    expect(evidenceFlagLabel("ungrounded_term:strictly")).toContain("strictly");
    expect(evidenceFlagLabel("ungrounded_number:6")).toContain("6");
  });
  it("has a safe fallback", () => {
    expect(evidenceFlagLabel("something_new")).toBe("Evidence needs review");
  });
});
