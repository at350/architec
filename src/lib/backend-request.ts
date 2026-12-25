const NOT_AVAILABLE = "The audit service is not available now. Try again in a few minutes.";

export const BACKEND_TIMEOUT_MS = 30_000;
// This includes the time that a visitor with a slow connection needs to send the files.
export const UPLOAD_TIMEOUT_MS = 15 * 60_000;

/** Sends a request to the backend. If the backend does not answer in time, the result is a 503 response. */
export async function fetchBackend(url: string, init?: RequestInit, timeoutMs = BACKEND_TIMEOUT_MS): Promise<Response> {
  try {
    return await fetch(url, { ...init, cache: "no-store", signal: AbortSignal.timeout(timeoutMs) });
  } catch (error) {
    // The reason can contain internal addresses, so it goes only to the server log.
    console.error("Backend request failed", error);
    return Response.json({ detail: NOT_AVAILABLE }, { status: 503 });
  }
}
