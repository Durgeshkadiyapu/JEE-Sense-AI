// Browser regression checks for use with a disposable local preview.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const host = process.env.TEST_HOST;
if (
  !process.env.JEE_ISOLATED ||
  !["127.0.0.1", "localhost"].includes(new URL(host).hostname)
)
  throw Error("Use an isolated localhost preview");
const browser = await chromium.launch(
  process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : { channel: "chrome" },
);
const page = await browser.newPage({
  viewport: { width: 1440, height: 855 },
  reducedMotion: "no-preference",
});
page.setDefaultTimeout(10000);
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const nav = page.locator(".workspace");
const marker = nav.locator(".railMarker");
const active = nav.locator(".workspaceLink[aria-current]");
const shot = async (name) => {
  if (process.env.CAPTURE)
    await page.screenshot({
      path: process.env.CAPTURE + "/side-" + name + ".png",
    });
};
const check = async (compact) => {
  await page.waitForTimeout(490);
  const a = await active.boundingBox(),
    m = await marker.boundingBox();
  assert.ok(a && m);
  for (const k of ["x", "y", "width", "height"])
    assert.ok(Math.abs(a[k] - m[k]) <= 1, JSON.stringify({ a, m }));
  const body = await page.locator(".frameBody").first().boundingBox();
  assert.equal(body.x, compact ? 76 : 232);
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
    0,
  );
  assert.equal(await nav.evaluate((n) => n.scrollWidth - n.clientWidth), 0);
};
const open = async (route) => {
  await nav.locator('a[href="#' + route + '"]').click();
  await page.waitForURL("**/#" + route);
};
try {
  await page.goto(host + "/learn/#dashboard");
  await page.locator(".jeeDash #presets").waitFor();
  await shot("expanded");
  await check(false);
  await nav.getByLabel("Collapse sidebar").click();
  await check(true);
  await marker.evaluate((el) => {
    el.addEventListener(
      "transitionstart",
      (e) => {
        if (e.propertyName === "transform") el.dataset.moving = "yes";
      },
      { once: true },
    );
  });
  await open("library");
  await page.locator(".railMarker[data-moving=yes]").waitFor();
  console.log("Sliding transition fired");
  await page.locator("article .add").first().waitFor();
  await check(true);
  await nav.getByRole("link", { name: "Practice", exact: true }).hover();
  await page.locator(".railHint").waitFor();
  assert.notEqual(
    await nav
      .locator('a[href="#practice"] svg')
      .evaluate((n) => getComputedStyle(n).transform),
    "none",
  );
  await shot("compact");
  await page.reload();
  await check(true);
  for (const route of [
    "practice",
    "revision",
    "exam",
    "history",
    "performance",
    "mistakes",
    "study-plan",
    "assistant",
  ]) {
    await open(route);
    await check(true);
  }
  console.log("Compact navigation, marker geometry and persistence OK");
  await open("settings");
  await page.getByText("Appearance", { exact: true }).click();
  await page.getByText("Night", { exact: true }).click();
  await page
    .locator("#saved")
    .filter({ hasText: /^Saved$/ })
    .waitFor();
  await open("revision");
  await check(true);
  assert.notEqual(
    await marker.evaluate((m) => getComputedStyle(m).boxShadow),
    "none",
  );
  await shot("night");
  await page.setViewportSize({ width: 1171, height: 512 });
  await open("history");
  await check(true);
  await page.setViewportSize({ width: 390, height: 830 });
  await page.getByLabel("Open navigation").click();
  assert.equal(await nav.locator(".railToggle").isVisible(), false);
  assert.equal((await nav.boundingBox()).width, 232);
  await shot("mobile");
  await page.keyboard.press("Escape");
  assert.equal(await nav.isVisible(), false);
  await page.setViewportSize({ width: 1280, height: 775 });
  await check(true);
  await nav.getByLabel("Expand sidebar").click();
  await check(false);
  await shot("night-expanded");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open("practice");
  await check(false);
  assert.equal(
    await marker.evaluate((m) => getComputedStyle(m).transitionDuration),
    "0s",
  );
  assert.deepEqual(errors, []);
  console.log("Night, short screen, mobile drawer, restore, reduced motion OK");
} catch (e) {
  await shot("failed");
  throw e;
} finally {
  await browser.close();
}
