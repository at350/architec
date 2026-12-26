import sample from "../src/lib/sample-audit.json" with { type: "json" };
import { expect, test } from "./test";

test("the chart of two years shows each year", async ({ page }) => {
  const months = sample.analysis.monthlyBreakdown;
  const yearBefore = months.map((month) => ({ ...month, month: month.month.replace("2025", "2024") }));
  const analysis = { ...sample.analysis, monthlyBreakdown: [...yearBefore, ...months] };
  await page.route("**/api/audits/two-years/results", (route) =>
    route.fulfill({ json: { ...sample, audit_id: "two-years", analysis } }),
  );
  await page.addInitScript(() => localStorage.setItem("architec.audit-id", "two-years"));
  await page.goto("/results");
  const chart = page.locator("figure").first();
  await expect(chart.getByText("2024", { exact: true })).toBeVisible();
  await expect(chart.getByText("2025", { exact: true })).toBeVisible();
});
