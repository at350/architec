import { expect, test } from "./test";

for (const [path, title] of [
  ["/results?demo=1", "Audit results | Architec"],
  ["/results/deleted", "Audit deleted | Architec"],
]) {
  test(`${path} has the name of the site in its title`, async ({ page }) => {
    await page.goto(path);
    await expect(page).toHaveTitle(title);
  });
}
