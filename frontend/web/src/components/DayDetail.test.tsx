import { describe, expect, it } from "vitest";
import { hourlyInUse, inUseExplanation } from "./DayDetail";

describe("in use per device", () => {
  it("counts the same slots as the overview, for packets or organisations", () => {
    const packets = Array<number>(288).fill(300);           // background syncing in every slot
    const orgs = Array<number>(288).fill(2);
    for (let b = 7 * 12; b < 8 * 12; b++) orgs[b] = 15;     // real use 07:00-08:00
    expect(hourlyInUse(packets, 50, 5).reduce((a, b) => a + b, 0)).toBe(24 * 60);
    const byOrgs = hourlyInUse(orgs, 8, 5);
    expect(byOrgs[7]).toBe(60);
    expect(byOrgs.reduce((a, b) => a + b, 0)).toBe(60);
  });

  it("says which rule is used and why it falls back", () => {
    expect(inUseExplanation("orgs", 50, 8, "ok")).toContain("at least 8 different organisations");
    expect(inUseExplanation("packets", 50, undefined, "off")).toContain("at least 50 packets");
    expect(inUseExplanation("packets", 50, 8, "outdated")).toContain("not been recomputed yet");
  });
});
