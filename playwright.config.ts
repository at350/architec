import { defineConfig, devices } from "@playwright/test";

const FRONTEND_PORT = 3100;
const BACKEND_PORT = 8100;
const SEARCH_PORT = 8101;

/** Runs the real frontend and backend. Only services on the internet are replaced. Run `npm run build` first. */
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    trace: "retain-on-failure",
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH || undefined,
      // The maps need WebGL, also on a computer with no graphics card.
      args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
    },
  },
  webServer: [
    {
      command: "node e2e/fake-address-search.mjs",
      env: { PORT: String(SEARCH_PORT) },
      port: SEARCH_PORT,
    },
    {
      command: `${process.env.PYTHON || ".venv/bin/python"} -m uvicorn backend.app.main:app --port ${BACKEND_PORT}`,
      // Empty keys: the audit must work without AI and without NOAA, and a test must not cost money.
      env: {
        ANTHROPIC_API_KEY: "",
        NOAA_API_TOKEN: "",
        DATABASE_URL: "",
        SUPABASE_URL: "",
        NEXT_PUBLIC_SUPABASE_URL: "",
        // All tests are one visitor.
        ARCHITEC_DAILY_AUDITS_PER_VISITOR: "0",
        ARCHITEC_DAILY_NEW_AUDITS_PER_VISITOR: "0",
      },
      port: BACKEND_PORT,
    },
    {
      command: `npx next start --port ${FRONTEND_PORT}`,
      env: {
        ARCHITEC_BACKEND_URL: `http://127.0.0.1:${BACKEND_PORT}`,
        PHOTON_URL: `http://127.0.0.1:${SEARCH_PORT}/api`,
        NOMINATIM_URL: "off",
      },
      port: FRONTEND_PORT,
    },
  ],
});
