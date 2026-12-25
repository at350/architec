import { expect, test as base } from "@playwright/test";

const EMPTY_MAP_STYLE = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#dddddd" } }],
};

/** A page that uses no service on the internet, and that fails the test if a script on the page fails. */
export const test = base.extend({
  page: async ({ page }, provide) => {
    const problems: string[] = [];
    page.on("pageerror", (error) => problems.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error") {
        problems.push(message.text());
      }
    });
    await page.route(/^https:\/\//, (route) => {
      if (route.request().url().includes("/styles/")) {
        return route.fulfill({ json: EMPTY_MAP_STYLE, headers: { "Access-Control-Allow-Origin": "*" } });
      }
      // Web fonts are not necessary for the tests.
      return route.request().resourceType() === "stylesheet"
        ? route.fulfill({ contentType: "text/css", body: "" })
        : route.abort();
    });
    await provide(page);
    expect(problems, "errors in the browser console").toEqual([]);
  },
});

export { expect };
