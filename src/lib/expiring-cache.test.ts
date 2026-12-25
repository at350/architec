import assert from "node:assert/strict";
import { test } from "node:test";

import { ExpiringCache } from "./expiring-cache.ts";

test("returns a value until its time ends", () => {
  const cache = new ExpiringCache<string[]>(5, 1000);
  cache.set("a", [], 0);
  assert.deepEqual(cache.get("a", 999), []);
  assert.equal(cache.get("a", 1000), undefined);
});

test("removes the oldest value when it is full", () => {
  const cache = new ExpiringCache<number>(2, 1000);
  cache.set("a", 1, 0);
  cache.set("b", 2, 0);
  cache.set("a", 3, 0);
  cache.set("c", 4, 0);
  assert.equal(cache.get("b", 1), undefined);
  assert.equal(cache.get("a", 1), 3);
  assert.equal(cache.get("c", 1), 4);
});
