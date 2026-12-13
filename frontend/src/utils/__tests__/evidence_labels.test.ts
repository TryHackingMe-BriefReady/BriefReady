import { describe, expect, it } from "vitest";
import { evidenceFlagLabel } from "../../components/StatusBadges";

describe("evidenceFlagLabel", () => {
  it("explains ungrounded numbers and terms in plain English", () => {
    expect(evidenceFlagLabel("ungrounded_number:1200")).toContain("1200");
    expect(evidenceFlagLabel("ungrounded_term:guaranteed")).toContain("guaranteed");
    expect(evidenceFlagLabel("low_overlap")).toContain("few words");
  });
});
