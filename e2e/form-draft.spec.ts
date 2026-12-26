import { expect, test } from "./test";
import { openBillsStep, runTypedAudit } from "./typed-audit";

test("a refresh keeps the typed form", async ({ page }) => {
  await openBillsStep(page);
  await page.getByLabel("Type the numbers").check();
  const field = page.getByLabel(/^Electricity, /).first();
  await field.fill("120,500");

  await page.reload();
  await expect(field).toHaveValue("120,500");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByLabel("Floor area")).toHaveValue("100000");
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByText("Selected: Test Tower")).toBeVisible();
});

test("the form does not stay in the browser after the audit", async ({ page }) => {
  await runTypedAudit(page);
  expect(await page.evaluate(() => sessionStorage.getItem("architec.form-draft"))).toBeNull();
});

test("a phone shows the full numbers of the bills", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await openBillsStep(page);
  await page.getByLabel("Type the numbers").check();
  // One month of the example building.
  for (const [name, value] of [["Electricity", "1449926.9"], ["Gas", "96634.25"], ["Total cost", "251294.55"]]) {
    const field = page.getByLabel(new RegExp(`^${name}, `)).first();
    await field.fill(value);
    expect(await field.evaluate((input) => input.scrollWidth - input.clientWidth)).toBeLessThanOrEqual(0);
  }
});
