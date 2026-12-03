import { withTooltipOnPage } from "./Chart";

describe("chart tooltips", () => {
  it("go on the page, so the chart's clipped box does not cut them off", () => {
    const formatter = () => "x";
    const out = withTooltipOnPage({ tooltip: { trigger: "axis", formatter }, series: [] });
    expect(out.tooltip).toEqual({ trigger: "axis", formatter, appendTo: "body" });
    expect(withTooltipOnPage({ tooltip: [{ trigger: "item" }] }).tooltip).toEqual([{ trigger: "item", appendTo: "body" }]);
  });
  it("leave a chart without a tooltip as it is", () => {
    const option = { series: [] };
    expect(withTooltipOnPage(option)).toBe(option);
  });
});
