import assert from "node:assert/strict";
import { test } from "node:test";

import type { AuditStatus } from "./audit-api.ts";
import { waitForAudit } from "./audit-polling.ts";

const sleep = async () => {};

function status(value: AuditStatus["status"], error: string | null = null) {
  return { status: value, stage: "report", error } as AuditStatus;
}

test("waits more than three minutes for a slow audit", async () => {
  let checks = 0;
  const result = await waitForAudit({
    sleep,
    getStatus: async () => status(++checks < 300 ? "running" : "completed"),
  });
  assert.equal(result.status, "completed");
  assert.equal(checks, 300);
});

test("does not return an audit that never finishes", async () => {
  await assert.rejects(waitForAudit({ sleep, getStatus: async () => status("running") }), /did not finish/);
});

test("reports the reason when the audit fails", async () => {
  await assert.rejects(waitForAudit({ sleep, getStatus: async () => status("failed", "No data") }), /No data/);
});

test("continues after a short network problem, but not a long one", async () => {
  let checks = 0;
  const recovered = await waitForAudit({
    sleep,
    getStatus: async () => {
      checks += 1;
      if (checks < 5) throw new Error("offline");
      return status("completed");
    },
  });
  assert.equal(recovered.status, "completed");
  await assert.rejects(
    waitForAudit({
      sleep,
      getStatus: async () => {
        throw new Error("offline");
      },
    }),
    /offline/,
  );
});
