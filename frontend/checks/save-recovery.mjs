// Run only on a disposable preview with an isolated student database.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
const origin = process.env.TEST_HOST;
if (
  process.env.JEE_ISOLATED !== "1" ||
  !["127.0.0.1", "localhost"].includes(new URL(origin).hostname)
)
  throw Error("Use isolated localhost only");
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
const context = await browser.newContext({
  viewport: { width: 1366, height: 840 },
  reducedMotion: "reduce",
});
const p = await context.newPage();
const errors = [];
p.setDefaultTimeout(15000);
p.on("pageerror", (e) => errors.push(e.message));
const loc = (s) => p.locator(s).first();
const click = (s) => p.getByText(s, { exact: true }).first().click();
const go = async (hash) => {
  await p.goto(origin + "/learn/#" + hash);
};
const fail = { status: 503, contentType: "application/json", body: "{}" };
const saved = () =>
  p
    .locator(".draftInfo [role=status]")
    .filter({ hasText: /^Saved$/ })
    .first()
    .waitFor();
try {
  await go("account");
  await loc("#swap").click();
  await loc("#name").fill("qa_" + randomBytes(5).toString("hex"));
  await loc("#pw").fill(randomBytes(16).toString("hex"));
  await loc(".submit").click();
  await click("Skip for now");
  await click("Confirm plan");
  await click("Continue");
  await loc(".jeeDash #presets").waitFor();
  await go("settings");
  await p.getByLabel("Full name").waitFor();
  await p.route("**/mock/profile", (r) =>
    r.request().method() === "PUT" ? r.fulfill(fail) : r.continue(),
  );
  await p.getByLabel("Full name").fill("Meera Rao");
  await loc('.workspace a[href="#dashboard"]').click();
  await loc(".statusError button").waitFor();
  assert.equal(new URL(p.url()).hash, "#settings");
  await p.unroute("**/mock/profile");
  await loc(".statusError button").click();
  await loc("#saved")
    .filter({ hasText: /^Saved$/ })
    .waitFor();
  await go("dashboard");
  await p
    .getByText(/Welcome.*Meera/)
    .first()
    .waitFor();
  console.log("Failed settings write preserved, retry persisted");
  await go("library");
  await loc("article .add").waitFor();
  await p.route("**/mock/library?*", (r) => r.fulfill(fail), { times: 2 });
  const search = p.getByLabel("Search questions");
  await search.fill("organic");
  await click("Retry search");
  await loc("article .add").waitFor();
  assert.equal(await search.inputValue(), "organic");
  await loc("article .add").click();
  await loc("#set").click();
  await click("Start practice");
  await loc(".choice").waitFor();
  let writes = 0;
  await p.route(
    "**/practice-draft",
    async (r) => {
      writes++;
      const res = await r.fetch();
      assert.ok(res.ok());
      await r.abort();
    },
    { times: 1 },
  );
  await loc(".choice").click();
  await saved();
  assert.equal(writes, 1);
  await p.reload();
  await loc(".choice[aria-pressed=true]").waitFor();
  const second = await p.context().newPage();
  await second.goto(p.url());
  await second.locator(".choice[aria-pressed=true]").waitFor();
  await p.locator(".choice").nth(1).click();
  await saved();
  await second.locator(".choice").nth(2).click();
  await second
    .locator(".draftInfo button")
    .filter({ hasText: "Reload" })
    .first()
    .waitFor({ timeout: 6000 });
  await second.close();
  await p.reload();
  await loc(".choice[aria-pressed=true]").waitFor();
  assert.equal(
    await p.locator(".choice").nth(1).getAttribute("aria-pressed"),
    "true",
  );
  console.log(
    "Search retry, lost practice acknowledgement and conflicting tab OK",
  );
  const practiceId = p.url().split("/").pop();
  await click("Check answer");
  await loc(".subjectReport").waitFor();
  // Create a known incorrect response even when the selected option was correct.
  await p.evaluate(async (id) => {
    const call = async (path, data) => {
      const res = await fetch(
        "/api/v1/mock/" + path,
        data
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(data),
            }
          : {},
      );
      if (!res.ok) throw Error(path);
      return res.json();
    };
    const first = await call("attempt/" + id);
    if (first.result.score === 4) {
      const next = await call("practice", {
        ids: [first.questions[0].record_id],
      });
      location.hash = "attempt/" + next.attempt_id;
    }
  }, practiceId);
  if (!p.url().endsWith(practiceId)) {
    await loc(".choice").click();
    await saved();
    await click("Check answer");
    await loc(".subjectReport").waitFor();
  }
  await go("mistakes");
  const note = p.getByLabel("My note");
  await note.waitFor();
  let release;
  const waiting = new Promise((done) => {
    release = done;
  });
  await p.route(
    "**/mock/mistakes/*/*",
    async (r) => {
      await waiting;
      await r.continue();
    },
    { times: 1 },
  );
  const sent = p.waitForRequest(
    (r) => r.url().includes("/mistakes/") && r.method() === "PUT",
  );
  await note.fill("Check");
  await sent;
  try {
    assert.ok(await note.isEditable());
    await note.fill("Check units and signs");
  } finally {
    release();
  }
  await loc('.workspace a[href="#revision"]').click();
  await loc(".planList").waitFor();
  await go("mistakes");
  assert.equal(await note.inputValue(), "Check units and signs");
  console.log("Notebook edits during slow write and immediate navigation OK");
  await go("exam");
  await click("Start 180-minute exam");
  await loc(".choice").waitFor();
  await p.evaluate(() => {
    const now = Date.now;
    Date.now = () => now() + 4 * 3600000;
  });
  await p.waitForTimeout(1100);
  assert.match(await loc(".examTime").innerText(), /^02:59:/);
  await p.route(
    "**/mock/exams/*",
    async (r) => {
      assert.ok((await r.fetch()).ok());
      await r.abort();
    },
    { times: 1 },
  );
  await loc(".choice").click();
  await saved();
  await click("Mark for review");
  await saved();
  await p.reload();
  await loc(".choice[aria-pressed=true]").waitFor();
  await click("Section B");
  await p.getByLabel("Numerical answer").fill("0");
  await saved();
  await p.reload();
  assert.equal(await p.getByLabel("Numerical answer").inputValue(), "0");
  let submits = 0;
  await p.route("**/submit?revision=*", async (r) => {
    submits++;
    assert.ok((await r.fetch()).ok());
    await r.abort();
  });
  await click("Submit test");
  await click("Confirm submission");
  await loc("#score, .subjectReport").waitFor();
  if (await loc("#score").isVisible()) await loc("#score").click();
  await loc(".subjectReport").waitFor();
  assert.equal(submits, 1);
  assert.deepEqual(errors, []);
  console.log("Mock resume, numerical zero, lost submission and results OK");
} finally {
  await browser.close();
}
