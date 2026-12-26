import type { BuildingInfo } from "./analysis.ts";
import type { TypedMonth } from "./typed-readings.ts";

const DRAFT_KEY = "architec.form-draft";

/** What the visitor typed in the audit form. Browsers do not let a page keep the selected files. */
export interface FormDraft {
  step: number;
  addressSearch: string;
  building: BuildingInfo;
  billSource: "files" | "typed";
  lastBillMonth: string;
  typedValues: Record<string, TypedMonth>;
}

// The storage of the tab: a refresh keeps it, and the browser deletes it when the tab closes.
function getStorage(): Storage | null {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

export function saveFormDraft(draft: FormDraft, storage: Pick<Storage, "setItem"> | null = getStorage()) {
  try {
    storage?.setItem(DRAFT_KEY, JSON.stringify(draft));
  } catch {
    // Storage is full or blocked. Then a refresh loses the form, but the page must still work.
  }
}

export function loadFormDraft(storage: Pick<Storage, "getItem"> | null = getStorage()): FormDraft | null {
  try {
    const draft = JSON.parse(storage?.getItem(DRAFT_KEY) ?? "null") as FormDraft | null;
    return draft?.building && draft.typedValues ? draft : null;
  } catch {
    return null;
  }
}

export function forgetFormDraft(storage: Pick<Storage, "removeItem"> | null = getStorage()) {
  try {
    storage?.removeItem(DRAFT_KEY);
  } catch {
    // Storage is blocked, so there is no draft to remove.
  }
}
