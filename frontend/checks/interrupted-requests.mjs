// Fault injection against a disposable local preview only.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const origin = process.env.TEST_HOST;
if (
  process.env.JEE_ISOLATED !== "1" ||
  !["127.0.0.1", "localhost"].includes(new URL(origin).hostname)
)
  throw Error("Isolated local preview required");
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
try {
  const p = await browser.newPage({ reducedMotion: "reduce" });
  p.setDefaultTimeout(18000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const click = (text) => p.getByText(text, { exact: true }).first().click();
  let reads = 0;
  await p.route("**/mock/dashboard/home", (route) =>
    ++reads === 1
      ? route.fulfill({
          status: 502,
          contentType: "text/html",
          body: "Bad gateway",
        })
      : route.continue(),
  );
  await p.goto(origin + "/learn/#dashboard");
  await p
    .getByText(/^Welcome/)
    .first()
    .waitFor();
  assert.equal(reads, 2);
  console.log("Dashboard recovered from one 502");
  await p.goto(origin + "/learn/#exam");
  await click("Start 180-minute exam");
  let writes = 0;
  await p.route("**/mock/exams/*", async (route) => {
    if (route.request().method() !== "PUT") return route.continue();
    writes++;
    const response = await route.fetch();
    assert.ok(response.ok());
    await route.fulfill({ status: 504, body: "Gateway timeout" });
  });
  await p.locator(".choice").first().click();
  await p
    .locator(".draftInfo [role=status]")
    .filter({ hasText: /^Saved$/ })
    .first()
    .waitFor();
  await p.reload();
  await p.locator(".choice[aria-pressed=true]").waitFor();
  assert.equal(writes, 1);
  let submissions = 0;
  await p.route("**/submit?revision=*", (route) =>
    ++submissions === 1
      ? route.fulfill({ status: 503, body: "Try again" })
      : route.continue(),
  );
  await click("Submit test");
  await click("Confirm submission");
  await click("Review & submit");
  assert.equal(submissions, 1);
  await click("Confirm submission");
  await p.locator("#finale").waitFor();
  assert.equal(submissions, 2);
  console.log("Failed submission required explicit confirmation before retry");
  assert.deepEqual(errors, []);
  console.log(
    "Exam answer survived a lost save response and reload with one write",
  );
} finally {
  await browser.close();
}
