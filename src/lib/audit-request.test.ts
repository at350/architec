import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { messageForError, messageForResponse, requestJson, VisitorError } from "./audit-request.ts";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

function answerWith(answer: () => Response) {
  globalThis.fetch = async () => answer();
}

test("a validation error does not show object text", () => {
  const message = messageForResponse(422, { detail: [{ loc: ["body", "building", "yearBuilt"], msg: "too large" }] });
  assert.match(message, /Check each step/);
  assert.doesNotMatch(message, /object Object/);
});

test("server text for visitors stays, and internal text does not", () => {
  assert.equal(messageForResponse(429, { detail: "You can run 3 audits each day." }), "You can run 3 audits each day.");
  assert.doesNotMatch(messageForResponse(503, { error: "Audit backend request failed: ECONNREFUSED" }), /ECONNREFUSED/);
});

test("requests return the JSON body", async () => {
  answerWith(() => Response.json({ audit_id: "a1" }));
  assert.deepEqual(await requestJson("/api/audits"), { audit_id: "a1" });
});

test("a lost connection and an HTML answer give useful text", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };
  await assert.rejects(requestJson("/api/audits"), /internet connection/);

  answerWith(() => new Response("<html>Payload too large</html>", { status: 413 }));
  await assert.rejects(requestJson("/api/audits"), /too large to send together/);

  answerWith(() => new Response("<html></html>"));
  await assert.rejects(requestJson("/api/audits"), VisitorError);
});

test("an unexpected error does not show its internal text", () => {
  assert.doesNotMatch(messageForError(new TypeError("x is undefined")), /undefined/);
  assert.equal(messageForError(new VisitorError("No bill data.")), "No bill data.");
});

test("only a service that does not answer is a temporary problem", async () => {
  const isTemporary = async (answer: () => Response) => {
    answerWith(answer);
    const error = await requestJson("/api/audits/a/status").catch((reason: unknown) => reason);
    assert.ok(error instanceof VisitorError);
    return error.temporary;
  };
  assert.equal(await isTemporary(() => new Response("{}", { status: 503 })), true);
  assert.equal(
    await isTemporary(() => {
      throw new TypeError("Failed to fetch");
    }),
    true,
  );
  assert.equal(await isTemporary(() => new Response("{}", { status: 401 })), false);
});
