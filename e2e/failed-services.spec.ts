import { expect, test } from "./test";
import { runTypedAudit } from "./typed-audit";

test("a failed address search shows a text for visitors", async ({ page }) => {
  // The page logs no error for a status of 200.
  await page.route("**/api/geocode**", (route) => route.fulfill({ contentType: "text/html", body: "<html>Error</html>" }));
  await page.goto("/audit");
  await page.getByLabel("Address or name of the building").fill("100 Example Street");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("The address search did not answer.")).toBeVisible();
});

test("the 3D view can load again after a failure", async ({ page }) => {
  await runTypedAudit(page);
  // A status of 200 with incorrect content, because the browser logs an error for other failures.
  await page.route("**/visualization", (route) => route.fulfill({ contentType: "text/html", body: "<html>Error</html>" }));
  await page.getByRole("link", { name: "Open the 3D view" }).click();
  await expect(page.getByText("The 3D view did not load.")).toBeVisible();

  await page.unroute("**/visualization");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("Highest loss")).toBeVisible();
});
