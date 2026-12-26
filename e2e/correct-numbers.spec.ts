import { expect, test } from "./test";
import { runTypedAudit } from "./typed-audit";

test("a visitor can leave the page while the results are calculated again", async ({ page }) => {
  await runTypedAudit(page);
  const oldCost = await page.locator("dd").first().textContent();
  await page.getByRole("link", { name: "Correct the numbers from your bills" }).click();
  await page.getByLabel(/^Total cost, /).first().fill("90000");

  // The answer about the status waits until the visitor is on a different page.
  let answer = () => {};
  const hasLeft = new Promise<void>((resolve) => (answer = resolve));
  await page.route("**/status", async (route) => {
    await hasLeft;
    await route.continue();
  });
  await page.getByRole("button", { name: "Calculate the results again" }).click();
  await page.waitForRequest("**/status");
  await page.getByRole("link", { name: "Architec", exact: true }).click();
  await page.waitForURL((url) => url.pathname === "/");
  const results = page.waitForResponse("**/results");
  answer();
  await results;
  await page.waitForTimeout(500);
  expect(new URL(page.url()).pathname).toBe("/");

  await page.goto("/results");
  await expect(page.getByText("Energy cost for one year")).toBeVisible();
  await expect(page.locator("dd").first()).not.toHaveText(oldCost ?? "");
});
