import type { AuditStatus } from "./audit-api";
import { VisitorError } from "./audit-request.ts";

const POLL_INTERVAL_MS = 1500;
// A large scanned set of bills can take many minutes.
const MAX_WAIT_MS = 20 * 60 * 1000;
// A short network problem must not stop an audit that still runs.
const MAX_FAILED_CHECKS = 5;

interface WaitOptions {
  getStatus: () => Promise<AuditStatus>;
  onStatus?: (status: AuditStatus) => void;
  sleep?: (milliseconds: number) => Promise<unknown>;
}

/** Wait for the end of an audit. Throws if it fails, so that callers never open incomplete results. */
export async function waitForAudit({
  getStatus,
  onStatus,
  sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
}: WaitOptions): Promise<AuditStatus> {
  let failedChecks = 0;

  for (let waited = 0; waited < MAX_WAIT_MS; waited += POLL_INTERVAL_MS) {
    await sleep(POLL_INTERVAL_MS);

    let status: AuditStatus;
    try {
      status = await getStatus();
      failedChecks = 0;
    } catch (error) {
      failedChecks += 1;
      if (failedChecks >= MAX_FAILED_CHECKS) {
        throw error;
      }
      continue;
    }

    onStatus?.(status);
    if (status.status === "failed") {
      throw new VisitorError(status.error || "The audit stopped before it was complete.");
    }
    if (status.status === "completed" || status.status === "needs_review") {
      return status;
    }
  }

  throw new VisitorError("The audit did not finish in 20 minutes. Please run it again.");
}
