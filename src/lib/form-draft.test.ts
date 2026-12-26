import assert from "node:assert/strict";
import { test } from "node:test";

import { forgetFormDraft, loadFormDraft, saveFormDraft, type FormDraft } from "./form-draft.ts";

function memoryStorage() {
  const items = new Map<string, string>();
  return {
    items,
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
    removeItem: (key: string) => void items.delete(key),
  };
}

const draft = {
  step: 3,
  addressSearch: "100 Example Street",
  building: { address: "100 Example Street", squareFeet: 5000 },
  billSource: "typed",
  lastBillMonth: "2025-12",
  typedValues: { "2025-12": { kwh: "1,200", therms: "", cost: "" } },
} as unknown as FormDraft;

test("keeps the form until it is forgotten", () => {
  const storage = memoryStorage();
  saveFormDraft(draft, storage);
  assert.deepEqual(loadFormDraft(storage), draft);
  forgetFormDraft(storage);
  assert.equal(loadFormDraft(storage), null);
});

test("starts with an empty form if the saved text is not correct or storage is blocked", () => {
  const storage = memoryStorage();
  for (const text of ["{", "null", "{}", "[]"]) {
    storage.items.set("architec.form-draft", text);
    assert.equal(loadFormDraft(storage), null);
  }
  assert.equal(loadFormDraft(null), null);
});
