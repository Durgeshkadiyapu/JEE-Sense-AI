// Read-only contract check against the running development proxy.
import assert from "node:assert/strict";
const origin = "http://localhost:5174";
const base = origin + "/api/v1/mock/";
async function read(path) {
  const response = await fetch(base + path, {
    headers: { Origin: origin },
    signal: AbortSignal.timeout(90000),
  });
  assert.equal(response.status, 200, path + " returned " + response.status);
  assert.equal(response.headers.get("x-jee-bank"), "original-preview");
  return response;
}
const overview = await (await read("overview")).json();
assert(overview.records > 0);
const library = await (await read("library?limit=1&supplemental=true")).json();
assert.equal(library.bank_total, overview.records);
const question = library.items[0];
assert.match(question.paper, /^PREVIEW_/);
assert(!("printed_answer" in question));
const image = await read(
  "library/" + encodeURIComponent(question.record_id) + "/image",
);
assert.match(image.headers.get("content-type"), /^image\//);
assert((await image.arrayBuffer()).byteLength > 0);
const blocked = await fetch(base + "overview", {
  headers: { Origin: "https://other.invalid" },
});
assert([403, 404].includes(blocked.status));
console.log(
  "Render proxy OK · " +
    overview.records +
    " exercises · image loaded · foreign origin blocked",
);
