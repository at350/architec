import { YEAR_COST, yearOfBills } from "./bills";
import { expect, test } from "./test";

test("a visitor does a full audit from the address to the report", async ({ page }) => {
  await page.goto("/audit");
  await page.getByLabel("Address or name of the building").fill("100 Example Street");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("Selected: Test Tower, 100 Example Street, Chicago, Illinois 60606")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  await page.getByLabel("Floor area").fill("100000");
  await page.getByLabel("Year of construction").fill("1985");
  await page.getByLabel("Number of floors").fill("5");
  await page.getByLabel("Opening hours").fill("60");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Heating and cooling").selectOption({ label: "Not sure" });
  await page.getByRole("button", { name: "Continue" }).click();

  await page.locator("input[type=file]").setInputFiles(yearOfBills());
  await expect(page.getByText("12 files ready")).toBeVisible();
  await page.getByRole("button", { name: "Run the audit" }).click();

  await page.waitForURL("**/results");
  const yearCost = `$${Math.round(YEAR_COST).toLocaleString("en-US")}`;
  await expect(page.getByText(yearCost).first()).toBeVisible();

  await page.reload();
  await expect(page.getByText(yearCost).first()).toBeVisible();

  await page.goto("/report");
  await expect(page.getByRole("heading", { name: "Energy audit report" })).toBeVisible();
  await expect(page.locator(".markdown-report")).not.toBeEmpty();
  await expect(page.getByText(yearCost).first()).toBeVisible();

  await page.goto("/results/3d");
  await expect(page.getByText("Highest loss")).toBeVisible();
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
});

test("another visitor cannot open the audit", async ({ page }) => {
  const building = {
    address: "100 Example Street, Chicago, Illinois",
    lat: 41.88,
    lng: -87.64,
    buildingType: "office",
    squareFeet: 100000,
    yearBuilt: 1985,
    floors: 5,
    operatingHours: 60,
    occupancy: 80,
    hvacType: "unknown",
    lightingType: "led",
    hasRenovations: false,
  };
  await page.goto("/");
  const auditId = await page.evaluate(async (body) => {
    const response = await fetch("/api/audits", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ building: body }),
    });
    return (await response.json()).audit_id as string;
  }, building);
  expect(auditId).toBeTruthy();

  const statusPath = `/api/audits/${auditId}/status`;
  expect((await page.request.get(statusPath)).status()).toBe(200);
  await page.context().clearCookies();
  expect((await page.request.get(statusPath)).status()).toBeGreaterThanOrEqual(401);
});

for (const path of ["/", "/results?demo=1", "/report?demo=1", "/results"]) {
  test(`${path} opens without an error`, async ({ page }) => {
    await page.goto(path);
    await expect(page.locator("h1").first()).toBeVisible();
  });
}

test("the total follows the selected upgrades", async ({ page }) => {
  await page.goto("/results?demo=1");
  const upgrades = page.getByRole("region", { name: "Upgrades, largest savings first" });
  const total = upgrades.getByRole("status");
  const all = await total.textContent();
  await upgrades.getByRole("checkbox").first().uncheck();
  await expect(total).toContainText("3 selected upgrades");
  expect(await total.textContent()).not.toBe(all);
  for (const checkbox of await upgrades.getByRole("checkbox").all()) {
    await checkbox.uncheck();
  }
  await expect(total).toHaveText("Select one upgrade or more to see the total.");
});

for (const path of ["/", "/audit", "/results?demo=1", "/report?demo=1", "/no-such-page"]) {
  test(`${path} refuses a script that an attacker adds`, async ({ browser, baseURL }) => {
    const page = await browser.newPage({ baseURL });
    await page.route(/^https:\/\//, (route) => route.abort());
    // The attacker can put text into the HTML, but does not know the nonce.
    await page.route(path, async (route) => {
      const response = await route.fetch();
      const body = (await response.text()).replace("</body>", "<script>window.attacked = true</script></body>");
      expect(body).toContain("window.attacked");
      await route.fulfill({ response, body });
    });
    const refused = page.waitForEvent("console", (message) => message.text().includes("Content Security Policy"));
    await page.goto(path);
    await refused;
    expect(await page.evaluate(() => "attacked" in window)).toBe(false);
    await page.close();
  });
}

test("the audit starts with the address from the home page", async ({ page }) => {
  await page.goto("/");
  const address = page.getByLabel("Address of your building").first();
  await address.fill("100 Example Street");
  await address.press("Enter");
  await page.waitForURL("**/audit");
  await expect(page.getByText("Selected: Test Tower, 100 Example Street, Chicago, Illinois 60606")).toBeVisible();
});

test("a visitor opens a fix on the home page", async ({ page }) => {
  await page.goto("/");
  const boilers = page.getByRole("button", { name: /Tune the boilers/ });
  await boilers.click();
  await expect(boilers).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByRole("button", { name: /Reset the schedules/ })).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByText("Boilers and flues")).toBeVisible();
});

test("the table of monthly numbers does not make the home page too wide on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByText("Show the numbers").click();
  await expect(page.getByRole("table")).toBeVisible();
  const extraWidth = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(extraWidth).toBe(0);
});
