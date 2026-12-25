import assert from "node:assert/strict";
import { test } from "node:test";

import { parseReport } from "./report-blocks.ts";

test("reads a table, with or without outer lines", () => {
  const expected = [{ kind: "table", header: ["Upgrade", "Savings"], rows: [["Lighting", "$1,200"], ["Controls", ""]] }];
  assert.deepEqual(parseReport("| Upgrade | Savings |\n| :--- | ---: |\n| Lighting | $1,200 |\n| Controls |"), expected);
  assert.deepEqual(parseReport("Upgrade | Savings\n--- | ---\nLighting | $1,200\nControls |"), expected);
});

test("keeps the text before and after a table", () => {
  const blocks = parseReport("Costs:\n| A | B |\n|---|---|\n| 1 | 2 |\n\nEnd.");
  assert.deepEqual(blocks.map((block) => block.kind), ["paragraph", "table", "paragraph"]);
});

test("keeps an escaped vertical line in a cell", () => {
  assert.deepEqual(parseReport("| A | B |\n|---|---|\n| x \\| y | z |"), [
    { kind: "table", header: ["A", "B"], rows: [["x | y", "z"]] },
  ]);
});

test("does not make a table from a sentence with a vertical line", () => {
  assert.deepEqual(parseReport("Heating | cooling"), [{ kind: "paragraph", lines: ["Heating | cooling"] }]);
});

test("does not show separator lines", () => {
  assert.deepEqual(parseReport("One\n\n---\n\nTwo\n* * *"), [
    { kind: "paragraph", lines: ["One"] },
    { kind: "paragraph", lines: ["Two"] },
  ]);
});

test("reads headings and lists", () => {
  assert.deepEqual(parseReport("#### Deep\n- a\n- b\n3. c\n4. d"), [
    { kind: "heading", level: 1, text: "Deep" },
    { kind: "bullets", items: ["a", "b"] },
    { kind: "numbers", start: 3, items: ["c", "d"] },
  ]);
});

test("does not skip a heading level", () => {
  const levels = (markdown: string) =>
    parseReport(markdown).map((block) => (block.kind === "heading" ? block.level : null));
  assert.deepEqual(levels("# A\n### B\n### C\n## D\n### E"), [1, 2, 2, 2, 3]);
  assert.deepEqual(levels("## A\n# B\n## C"), [1, 1, 2]);
  assert.deepEqual(levels("# A\n## B\n### C\n#### D"), [1, 2, 3, 3]);
});
