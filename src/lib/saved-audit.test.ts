import assert from "node:assert/strict";
import { test } from "node:test";

import { forgetRunningAudit, getRunningAuditId, isSavedAuditRunning, loadSavedAudit, saveAuditId, saveRunningAuditId } from "./saved-audit.ts";

function memoryStorage() {
  const items = new Map<string, string>();
  return {
    items,
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
    removeItem: (key: string) => void items.delete(key),
  };
}

function respondWith(status: number, body: unknown = {}) {
  const urls: string[] = [];
  const fetcher = (async (url: string) => {
    urls.push(url);
    return new Response(JSON.stringify(body), { status });
  }) as unknown as typeof fetch;
  return { fetcher, urls };
}

test("makes no request when no audit is saved", async () => {
  const { fetcher, urls } = respondWith(200);
  assert.deepEqual(await loadSavedAudit(memoryStorage(), fetcher), { kind: "none" });
  assert.deepEqual(urls, []);
});

test("loads the results of the saved audit", async () => {
  const storage = memoryStorage();
  saveAuditId("abc", storage);
  const { fetcher, urls } = respondWith(200, { audit_id: "abc" });
  assert.deepEqual(await loadSavedAudit(storage, fetcher), { kind: "found", results: { audit_id: "abc" } });
  assert.deepEqual(urls, ["/api/audits/abc/results"]);
});

for (const status of [401, 404]) {
  test(`forgets the audit on status ${status}`, async () => {
    const storage = memoryStorage();
    saveAuditId("abc", storage);
    assert.deepEqual(await loadSavedAudit(storage, respondWith(status).fetcher), { kind: "none" });
    assert.equal(storage.items.size, 0);
  });
}

test("keeps the audit when the backend is not available", async () => {
  const storage = memoryStorage();
  saveAuditId("abc", storage);
  assert.deepEqual(await loadSavedAudit(storage, respondWith(503).fetcher), { kind: "error" });
  const offline = (async () => {
    throw new TypeError("Failed to fetch");
  }) as unknown as typeof fetch;
  assert.deepEqual(await loadSavedAudit(storage, offline), { kind: "error" });
  assert.equal(storage.items.size, 1);
});

test("continues when the browser blocks storage", async () => {
  saveAuditId("abc", null);
  assert.deepEqual(await loadSavedAudit(null, respondWith(200).fetcher), { kind: "none" });
});

test("remembers the running audit until it ends, apart from the last results", () => {
  const storage = memoryStorage();
  saveAuditId("last", storage);
  assert.equal(getRunningAuditId(storage), null);
  saveRunningAuditId("now", storage);
  assert.equal(getRunningAuditId(storage), "now");
  forgetRunningAudit(storage);
  assert.equal(getRunningAuditId(storage), null);
  assert.equal(storage.items.size, 1);
});

test("knows if the saved audit is the one that runs", () => {
  const storage = memoryStorage();
  assert.equal(isSavedAuditRunning(storage), false);
  saveAuditId("abc", storage);
  assert.equal(isSavedAuditRunning(storage), false);
  // The results of the saved audit stay correct while a different audit runs.
  saveRunningAuditId("new", storage);
  assert.equal(isSavedAuditRunning(storage), false);
  saveRunningAuditId("abc", storage);
  assert.equal(isSavedAuditRunning(storage), true);
});
