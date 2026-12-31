import { installGoogleFixture } from "./google-fixture.mjs";
// Run against a disposable app.preview instance with its own DB and no provider key.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
const origin = process.env.TEST_HOST || "";
if (
  !process.env.JEE_ISOLATED ||
  !["127.0.0.1", "localhost"].includes(new URL(origin).hostname)
)
  throw Error("Use isolated localhost only");
const out = process.env.CAPTURE || "./captures";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
const p = await browser.newPage({
  viewport: { width: 1366, height: 830 },
  reducedMotion: "reduce",
});
await installGoogleFixture(p);
p.setDefaultTimeout(9000);
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("response", (r) => {
  if (r.status() >= 400)
    errors.push(
      r.status() +
        " " +
        new URL(r.url()).pathname.split("/").slice(0, 5).join("/"),
    );
});
const loc = (s) => p.locator(s).first();
const click = (t) => p.getByText(t, { exact: true }).first().click();
const ready = (s) => loc(s).waitFor();
const shot = (name) => p.screenshot({ path: out + "/" + name + ".png" });
const nav = async (route, selector) => {
  if (!(await loc(".workspace").isVisible())) await loc(".openSpace").click();
  await loc('.workspace a[href="#' + route + '"]').click();
  await p.waitForURL("**/#" + route);
  await ready(selector);
  await p.waitForTimeout(160);
};
try {
  await p.goto(origin + "/learn/#account");
  await loc("#swap").click();
  await loc("#name").fill("qa_" + randomBytes(4).toString("hex"));
  await loc("#pw").fill(randomBytes(16).toString("hex"));
  await loc(".submit").click();
  await p.waitForURL("**/#setup");
  await click("Skip for now");
  await click("Confirm plan");
  await click("Continue");
  await ready(".jeeDash #presets");
  await nav("settings", ".page .tabs");
  await p.getByLabel("Full name").fill("Aarav Sharma");
  await ready("#saved");
  await p
    .locator("#saved")
    .filter({ hasText: /^Saved$/ })
    .waitFor();
  await nav("study-plan", ".daily");
  await p.locator(".daily input[type=range]").fill("25");
  await click("Update plan");
  await p.getByText("Start my session", { exact: true }).waitFor();
  await nav("dashboard", ".jeeDash #presets");
  await p
    .getByText(/Welcome.*Aarav/)
    .first()
    .waitFor();
  await p
    .locator(".jeeDash #presets button[aria-pressed=true]")
    .filter({ hasText: "25" })
    .waitFor();
  console.log("Profile and study plan OK");
  const rail = await loc(".workspace").elementHandle();
  await nav("library", "article .add");
  await p.getByLabel("Search questions").fill("organic");
  await p.waitForTimeout(750);
  await loc("article .add").click();
  await p.locator("article").nth(2).scrollIntoViewIfNeeded();
  await p.waitForTimeout(320);
  const pos = await p.evaluate(() => scrollY);
  await nav("practice", ".roomGrid");
  await nav("library", "article .add");
  assert.equal(await p.getByLabel("Search questions").inputValue(), "organic");
  assert.match(await loc("#set").innerText(), /1/);
  assert.ok(await rail.evaluate((el) => el.isConnected));
  await p.waitForFunction((y) => Math.abs(scrollY - y) < 8, pos, {
    timeout: 5000,
  });
  assert.ok(
    pos > 0 && Math.abs(pos - (await p.evaluate(() => scrollY))) < 8,
    "Restore scroll",
  );
  await p.goBack();
  await ready(".roomGrid");
  await p.goForward();
  await ready("article .add");
  assert.equal(await p.getByLabel("Search questions").inputValue(), "organic");
  console.log("Navigation, search and set OK");
  await nav("coach", ".desk");
  await p.getByLabel("Save concept chat").check();
  await p.getByPlaceholder("Explain inertia").fill("Explain inertia");
  await click("Explain concept");
  await click("Show answer");
  await shot("coach1366");
  await click("New chat");
  await click("Saved chats");
  await click("inertia · 1");
  await p.getByText("Read saved questions", { exact: true }).waitFor();
  p.once("dialog", (dialog) => dialog.accept());
  await p.getByLabel("Delete chat about inertia").click();
  await p.getByText("No saved chats yet.", { exact: true }).waitFor();
  console.log("Opt-in chat save, reopen and delete OK");
  await click("Plan a session");
  await loc(".desk select").selectOption("Physics");
  await click("Suggest a session");
  await click("Start session");
  await ready(".choice,[aria-label='Numerical answer']");
  if (await p.getByLabel("Numerical answer").count())
    await p.getByLabel("Numerical answer").fill("2");
  else await loc(".choice").click();
  await p.getByLabel("Collapse sidebar").click();
  assert.equal(
    await loc(".drill").evaluate((el) => getComputedStyle(el).paddingLeft),
    "76px",
  );
  await p.getByLabel("Expand sidebar").click();
  assert.equal(
    await loc(".drill").evaluate((el) => getComputedStyle(el).paddingLeft),
    "232px",
  );
  await click("End session");
  await click("Confirm submission");
  await loc(".mentorReview").click({ timeout: 18000 });
  await p.getByText("Back to results").waitFor();
  await p.reload();
  await p.getByText("Back to results").waitFor();
  await shot("feedback1366");
  await p.setViewportSize({ width: 390, height: 830 });
  await shot("feedback390");
  console.log("Session and feedback OK");
  await p.setViewportSize({ width: 390, height: 830 });
  await loc(".openSpace").click();
  await ready(".workspace.expanded");
  await p.keyboard.press("Escape");
  assert.equal(await loc(".openSpace").getAttribute("aria-expanded"), "false");
  for (const [route, selector] of Object.entries({
    settings: ".page .tabs",
    mistakes: ".journal .book",
    performance: ".spaceContent h1",
    revision: ".folio h1",
    history: ".folio h1",
    library: "article .add",
    dashboard: ".jeeDash #presets",
    coach: ".desk",
    assistant: ".mentor header",
  })) {
    if (route === "assistant") {
      await click("Worked examples");
      await ready(selector);
    } else await nav(route, selector);
    await p.waitForTimeout(350);
    for (const width of [320, 390, 768, 1171, 1280, 1440, 1920]) {
      await p.setViewportSize({ width, height: 830 });
      await p.waitForTimeout(65);
      const overflow = await p.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      );
      if (overflow > 1)
        errors.push(route + " overflow " + width + " by " + overflow);
      if (width === 390 || width === 1280) await shot(route + width + "ready");
    }
    await p.setViewportSize({ width: 390, height: 830 });
    console.log(route, "ready");
  }
  assert.deepEqual(errors, []);
} catch (e) {
  console.log(errors);
  await shot("checkfail");
  throw e;
} finally {
  await browser.close();
}
