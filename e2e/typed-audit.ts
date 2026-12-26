import type { Page } from "@playwright/test";

/** Goes through the audit form to the last step. */
export async function openBillsStep(page: Page) {
  await page.goto("/audit");
  await page.getByLabel("Address or name of the building").fill("100 Example Street");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByText("Selected: Test Tower").waitFor();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Floor area").fill("100000");
  await page.getByLabel("Year of construction").fill("1985");
  await page.getByLabel("Number of floors").fill("5");
  await page.getByLabel("Opening hours").fill("60");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
}

/** Does an audit with typed numbers, and stops at the results. It counts as one of the daily audits. */
export async function runTypedAudit(page: Page) {
  await openBillsStep(page);
  await page.getByLabel("Type the numbers").check();
  for (const [index, field] of (await page.getByLabel(/^Electricity, /).all()).entries()) {
    await field.fill(String(120000 + index * 1000));
  }
  await page.getByRole("button", { name: "Run the audit" }).click();
  await page.waitForURL("**/results");
}
