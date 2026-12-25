import "server-only";

import { fetchBackend } from "@/lib/backend-request";
import { getVisitorAddress } from "@/lib/visitor";

export function getBackendBaseUrl() {
  return process.env.ARCHITEC_BACKEND_URL || "http://127.0.0.1:8000";
}

export async function proxyToBackend(path: string, init?: RequestInit, timeoutMs?: number) {
  const headers = new Headers(init?.headers);
  // The backend uses this address for its daily limits.
  headers.set("X-Visitor-Address", await getVisitorAddress());
  return fetchBackend(`${getBackendBaseUrl()}${path}`, { ...init, headers }, timeoutMs);
}
