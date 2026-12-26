import { expect, test } from "./test";

test("a different address removes the building that was selected before", async ({ page }) => {
  await page.goto("/audit");
  const address = page.getByLabel("Address or name of the building");
  await address.fill("100 Example Street");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("Selected: Test Tower")).toBeVisible();

  await address.fill("999 Other Road");
  await expect(page.getByText("Selected: Test Tower")).toBeHidden();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("Search for your building and select it in the list.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Where is the building?" })).toBeVisible();
});
