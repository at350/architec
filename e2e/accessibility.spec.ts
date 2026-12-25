import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { expect, test } from "./test";

/** Waits until nothing moves or fades. Text that fades in has a low contrast for a moment. */
async function waitUntilSteady(page: Page) {
  const look = () =>
    page.evaluate(() =>
      Array.from(document.body.querySelectorAll("*"), (element) => {
        const { opacity, transform, color } = getComputedStyle(element);
        return `${opacity} ${transform} ${color}`;
      }).join("\n"),
    );
  let before = "";
  let steadyChecks = 0;
  await expect
    .poll(
      async () => {
        const now = await look();
        steadyChecks = now === before ? steadyChecks + 1 : 0;
        before = now;
        return steadyChecks;
      },
      { intervals: [200], timeout: 15_000, message: "the page continues to move" },
    )
    .toBeGreaterThanOrEqual(3);
}

/** Finds problems with labels, contrast and page structure. It cannot find all of them. */
async function expectAccessible(page: Page) {
  await waitUntilSteady(page);
  const { violations } = await new AxeBuilder({ page })
    .options({
      runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"],
      // Without this, axe downloads the style sheets of other sites.
      preload: false,
    })
    // The map is an extra. The address below it gives the same information as text.
    .exclude(".maplibregl-map")
    .analyze();
  const problems = violations.flatMap((violation) =>
    violation.nodes.map((node) => `${violation.id}: ${violation.help} (${node.target.join(" ")})`),
  );
  expect(problems).toEqual([]);
}

for (const path of ["/", "/results?demo=1", "/report?demo=1", "/results"]) {
  for (const width of [1280, 390]) {
    test(`${path} is accessible at ${width} pixels`, async ({ page }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      await expect(page.locator("h1").first()).toBeVisible();
      await expectAccessible(page);
    });
  }
}

test("each step of the audit form is accessible, and works with only a keyboard", async ({ page }) => {
  await page.goto("/audit");
  await expectAccessible(page);

  await page.getByLabel("Address or name of the building").focus();
  await page.keyboard.type("100 Example Street");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Selected: Test Tower")).toBeVisible();
  await expectAccessible(page);

  const continueWithKeyboard = async (nextHeading: string) => {
    await page.getByRole("button", { name: "Continue" }).focus();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("heading", { name: nextHeading })).toBeFocused();
    await expectAccessible(page);
  };

  await continueWithKeyboard("Describe the building");
  for (const [label, value] of [
    ["Floor area", "100000"],
    ["Year of construction", "1985"],
    ["Number of floors", "5"],
    ["Opening hours", "60"],
  ]) {
    await page.getByLabel(label).focus();
    await page.keyboard.type(value);
  }
  await continueWithKeyboard("What systems does it have?");
  await continueWithKeyboard("Add your utility bills");
});
