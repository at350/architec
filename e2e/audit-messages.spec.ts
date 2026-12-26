import { expect, test } from "./test";
import { openBillsStep } from "./typed-audit";

const NO_ENERGY = "The audit found no energy data in your files.";
const billWithNoText = { name: "empty.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n%%EOF") };

test("the message about a file goes away when the visitor changes the files", async ({ page }) => {
  await openBillsStep(page);
  await page.getByRole("button", { name: "Run the audit" }).click();
  await expect(page.getByText("Upload one utility bill or more")).toBeVisible();
  await page.locator("input[type=file]").setInputFiles(billWithNoText);
  await expect(page.getByText("Upload one utility bill or more")).toBeHidden();
});

test("a visitor who comes back sees why the audit stopped", async ({ page }) => {
  await openBillsStep(page);
  await page.locator("input[type=file]").setInputFiles(billWithNoText);

  let answer = () => {};
  const hasLeft = new Promise<void>((resolve) => (answer = resolve));
  await page.route("**/status", async (route) => {
    await hasLeft;
    await route.continue();
  });
  await page.getByRole("button", { name: "Run the audit" }).click();
  await page.waitForRequest("**/status");
  await page.getByRole("link", { name: "Architec", exact: true }).click();
  await page.waitForURL((url) => url.pathname === "/");
  answer();
  // Long enough for more than one question about the status.
  await page.waitForTimeout(3500);

  await page.goto("/audit");
  await expect(page.getByText(NO_ENERGY)).toBeVisible();
});
