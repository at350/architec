import assert from "node:assert/strict";
import { test } from "node:test";

import { addBillFiles } from "./bill-files.ts";

function makeFile(name: string, type = "application/pdf", size = 100) {
  return new File([new Uint8Array(size)], name, { type, lastModified: 1 });
}

test("adds new files and ignores a file that is already in the list", () => {
  const january = makeFile("january.pdf");
  const result = addBillFiles([january], [january, makeFile("february.pdf")], 24);
  assert.deepEqual(result.files.map((file) => file.name), ["january.pdf", "february.pdf"]);
  assert.equal(result.message, "");
});

test("names the files that it does not add", () => {
  const { files, message } = addBillFiles(
    [],
    [makeFile("notes.txt", "text/plain"), makeFile("scan.png", "image/png", 10 * 1024 * 1024 + 1), makeFile("blank.pdf", "application/pdf", 0)],
    24,
  );
  assert.equal(files.length, 0);
  assert.match(message, /notes\.txt\. Use PDF/);
  assert.match(message, /scan\.png\. Each file can have 10 MB/);
  assert.match(message, /blank\.pdf\. The file is empty/);
});

test("uses the file name when the system gives no type", () => {
  assert.equal(addBillFiles([], [makeFile("BILL.PDF", "")], 24).files.length, 1);
  assert.equal(addBillFiles([], [makeFile("IMG_0001.HEIC", "")], 24).files.length, 1);
  assert.equal(addBillFiles([], [makeFile("bill", "")], 24).files.length, 0);
});

test("stops at the largest number of files", () => {
  const { files, message } = addBillFiles([makeFile("1.pdf")], [makeFile("2.pdf"), makeFile("3.pdf")], 2);
  assert.equal(files.length, 2);
  assert.equal(message, "You can add 2 files at most.");
});
