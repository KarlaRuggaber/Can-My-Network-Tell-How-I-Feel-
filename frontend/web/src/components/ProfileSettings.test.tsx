import { describe, expect, it } from "vitest";
import { savedMessage } from "./ProfileSettings";

describe("saving a profile", () => {
  it("says plainly that it was saved", () => {
    expect(savedMessage({ name: "Karla", pending: false })).toBe("Saved.");
    expect(savedMessage({ name: "Karla", pending: false, night_isolated_dropped: [] })).toBe("Saved.");
    expect(savedMessage({ name: "Karla", pending: true })).toContain("next export run");
  });

  it("names a device the night rule no longer applies to (laptop removed from the profile)", () => {
    const text = savedMessage({ name: "Karla", pending: false, night_isolated_dropped: ["karla_laptop"] });
    expect(text).toContain("karla_laptop is no longer in this profile");
    expect(text).toContain("does not switch the rule back on");
    const two = savedMessage({ name: "Karla", pending: false, night_isolated_dropped: ["karla_laptop", "desk"] });
    expect(two).toContain("karla_laptop, desk are no longer in this profile");
  });
});
