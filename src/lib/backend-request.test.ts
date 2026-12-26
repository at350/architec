import assert from "node:assert/strict";
import { createServer, type RequestListener } from "node:http";
import type { AddressInfo } from "node:net";
import { test, type TestContext } from "node:test";

import { fetchBackend } from "./backend-request.ts";

async function startServer(t: TestContext, listener: RequestListener) {
  const server = createServer(listener);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}/status`;
}

test("passes the backend's answer on", async (t) => {
  const url = await startServer(t, (_request, response) => response.writeHead(404).end("no audit"));
  const response = await fetchBackend(url);
  assert.equal(response.status, 404);
  assert.equal(await response.text(), "no audit");
});

test("stops when the backend does not answer", async (t) => {
  t.mock.method(console, "error", () => {});
  const url = await startServer(t, () => {});
  const response = await fetchBackend(url, undefined, 50);
  assert.equal(response.status, 503);
  assert.match((await response.json()).detail, /not available/);
});

test("does not show internal addresses when the backend is off", async (t) => {
  t.mock.method(console, "error", () => {});
  const response = await fetchBackend("http://127.0.0.1:1/status");
  assert.equal(response.status, 503);
  assert.doesNotMatch(await response.text(), /127\.0\.0\.1|fetch failed/);
});
