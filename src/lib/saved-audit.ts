import type { AuditResultsBundle } from "./audit-api";

const STORAGE_KEY = "architec.audit-id";
const RUNNING_KEY = "architec.running-audit-id";

type SavedAudit =
  | { kind: "found"; results: AuditResultsBundle }
  | { kind: "none" }
  | { kind: "error" };

// Browsers can block storage. Then a refresh loses the audit, but the page must still work.
function getStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** Remember which audit to open after a page refresh. The access token stays in its cookie. */
export function saveAuditId(auditId: string, storage: Pick<Storage, "setItem"> | null = getStorage()) {
  try {
    storage?.setItem(STORAGE_KEY, auditId);
  } catch {
    // Storage is full or blocked.
  }
}

/** Forget the audit after its deletion. */
export function forgetAuditId(storage: Pick<Storage, "removeItem"> | null = getStorage()) {
  try {
    storage?.removeItem(STORAGE_KEY);
  } catch {
    // Storage is blocked, so there is no ID to remove.
  }
}

/** Remember the audit that runs now, so that a refresh of the page continues to wait for it. */
export function saveRunningAuditId(auditId: string, storage: Pick<Storage, "setItem"> | null = getStorage()) {
  try {
    storage?.setItem(RUNNING_KEY, auditId);
  } catch {
    // Storage is full or blocked.
  }
}

export function getRunningAuditId(storage: Pick<Storage, "getItem"> | null = getStorage()): string | null {
  return storage?.getItem(RUNNING_KEY) ?? null;
}

export function forgetRunningAudit(storage: Pick<Storage, "removeItem"> | null = getStorage()) {
  storage?.removeItem(RUNNING_KEY);
}

/** True while the audit that this browser opened last calculates again with corrected numbers. */
export function isSavedAuditRunning(storage: Pick<Storage, "getItem"> | null = getStorage()): boolean {
  const auditId = getRunningAuditId(storage);
  return auditId !== null && auditId === storage?.getItem(STORAGE_KEY);
}

/** Get the results of the audit that this browser opened last. */
export async function loadSavedAudit(
  storage: Pick<Storage, "getItem" | "removeItem"> | null = getStorage(),
  fetcher: typeof fetch = fetch,
): Promise<SavedAudit> {
  const auditId = storage?.getItem(STORAGE_KEY);
  if (!auditId) {
    return { kind: "none" };
  }

  try {
    const response = await fetcher(`/api/audits/${encodeURIComponent(auditId)}/results`, { cache: "no-store" });
    if (response.ok) {
      return { kind: "found", results: (await response.json()) as AuditResultsBundle };
    }
    if (response.status === 401 || response.status === 404) {
      // The access cookie has expired, or the audit does not exist.
      storage?.removeItem(STORAGE_KEY);
      return { kind: "none" };
    }
  } catch {
    // No connection. The audit can still exist, so keep its ID.
  }
  return { kind: "error" };
}
