const TRY_AGAIN = "Your form and your bills are still here. Try again in a few minutes.";

const MESSAGES = {
  offline: "The audit service did not answer. Check your internet connection, then try again.",
  unavailable: `The audit service is not available now. ${TRY_AGAIN}`,
  invalidForm: "The audit service did not accept the building details. Check each step, then try again.",
  tooLarge: "The bills are too large to send together. Remove some files, then try again.",
  noAccess: "This browser cannot open that audit. Start a new audit.",
  unknown: `The audit stopped because of an unexpected problem. ${TRY_AGAIN}`,
};

/** An error with text that a visitor can read. */
export class VisitorError extends Error {
  /** The service did not answer, so the audit can still be running. */
  readonly temporary: boolean;

  constructor(message: string, { temporary = false } = {}) {
    super(message);
    this.temporary = temporary;
  }
}

/** The text to show for a failed request. The server's own text is used only when it is written for visitors. */
export function messageForResponse(status: number, body: unknown): string {
  if (status === 401) {
    return MESSAGES.noAccess;
  }
  if (status === 422) {
    return MESSAGES.invalidForm;
  }
  if (status >= 500) {
    return MESSAGES.unavailable;
  }
  const { detail, error } = (body ?? {}) as { detail?: unknown; error?: unknown };
  const text = [detail, error].find((value) => typeof value === "string" && value.trim() !== "");
  if (typeof text === "string") {
    return text;
  }
  return status === 413 ? MESSAGES.tooLarge : MESSAGES.unknown;
}

/** Sends a request and returns its JSON. All failures become a VisitorError. */
export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new VisitorError(MESSAGES.offline, { temporary: true });
  }

  // A proxy can answer with an HTML error page.
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new VisitorError(messageForResponse(response.status, body), { temporary: response.status >= 500 });
  }
  if (body === null) {
    throw new VisitorError(MESSAGES.unknown);
  }
  return body as T;
}

/** The text to show for an error of any type. */
export function messageForError(error: unknown): string {
  return error instanceof VisitorError ? error.message : MESSAGES.unknown;
}
