import { chromium } from "playwright-core";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";
if (!process.env.JEE_ISOLATED)
  throw Error("Use isolated_smoke.py --dashboard --accounts");
const out = process.env.CAPTURE,
  ref = process.env.DASH_REF,
  host = process.env.TEST_HOST;
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({
  viewport: { width: 1521, height: 775 },
  deviceScaleFactor: 1.25,
});
const errors = [];
page.setDefaultTimeout(25000);
page.on("pageerror", (e) => errors.push(e.message));
const url = host + "/learn/#dashboard";
const loc = (s) => page.locator(s);
const click = (s) => page.getByText(s, { exact: true }).first().click();
const shot = async (name) => {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: out + "/" + name + ".png", fullPage: true });
};
const ready = () => loc(".hero .primary:enabled").waitFor();
const rects = async () =>
  console.log(
    await Promise.all(
      [
        "aside",
        "header",
        "h1",
        ".hero",
        ".ride",
        ".dialcard",
        ".sheet",
        ".up",
      ].map(async (s) => {
        const r = await loc(s).first().boundingBox();
        return [s, ...Object.values(r || {}).map(Math.round)].join(" ");
      }),
    ),
  );
const api = async (path, data, method = data ? "POST" : "GET") => {
  const res = await page.request.fetch(host + "/api/v1/mock/" + path, {
    data,
    method,
  });
  assert(res.ok(), path + " " + res.status());
  return res.json();
};
try {
  if (ref) {
    await page.goto(
      pathToFileURL(ref + "/reference/JEE-Sense-Dashboard-V2.1.html").href,
    );
    await shot("original");
    await rects();
    // Reference-only fixture to separate differences in layout from live content.
    const chapters = [
      ["Physics", "Projectile motion", 2],
      ["Chemistry", "Chemical bonding", 4],
      ["Mathematics", "Quadratics", 5],
    ].map(([subject, name, n], i) => ({
      id: String(i + 1),
      subject,
      name,
      recent: Array.from({ length: 5 }, (_, j) => j < n),
      due: [3, 1, 0][i],
    }));
    await page.route("**/dashboard/home", (r) =>
      r.fulfill({
        json: {
          name: "Aarav Sharma",
          minutes: 25,
          dateLabel: "Friday 18 December",
          returning: true,
          chapters,
          featuredIds: ["1", "2", "3"],
          recommendedId: "1",
          dueCount: 4,
          dueChapters: 2,
          mock: {
            title: "Full mock exam",
            description: "75 questions · 3 hours",
            status: "Not started",
          },
        },
      }),
    );
    await page.route("**/dashboard/preview", (r) =>
      r.fulfill({
        json: {
          ...r.request().postDataJSON(),
          count: 10,
          reviews: 3,
          reason:
            "You got 2 of your last 5 right. Start with 3 questions due for review.",
        },
      }),
    );
    await page.goto(url);
    await ready();
    await shot("matched");
    await rects();
    assert.deepEqual(await loc("#performance b").allTextContents(), [
      "40%",
      "80%",
      "100%",
    ]);
    await page.unrouteAll({ behavior: "wait" });
  }
  await page.goto(host + "/learn/");
  await page.goto(url);
  await ready();
  assert.equal(await loc("#performance b").first().textContent(), "Choose");
  await shot("guest");
  const name = "dash_" + randomBytes(6).toString("hex");
  await api("account/register", {
    username: name,
    password: randomBytes(16).toString("hex"),
  });
  const profile = await api("profile");
  await api(
    "profile",
    { ...profile, display_name: "Test Student", minutes: 25, onboarded: true },
    "PUT",
  );
  await page.reload();
  await ready();
  assert.equal(await loc(".dial strong").textContent(), "25");
  const fit = async (width) => {
    await page.setViewportSize({ width, height: width > 1200 ? 800 : 850 });
    await page.waitForTimeout(100);
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "overflow at " + width,
    );
    await shot("live" + width);
  };
  for (const w of [1917, 1440, 1366, 1024, 768, 390, 320]) await fit(w);
  await loc("#menu").click();
  await loc("aside.open").waitFor();
  await page.keyboard.press("Escape");
  assert(await loc("#menu").evaluate((el) => el.matches(":focus")));
  await fit(1440);
  await click("40 min");
  await ready();
  assert.match(await loc("#meta").innerText(), /16 questions/);
  await page.getByLabel("Add five minutes").click();
  await page.getByLabel("Study time in minutes").press("ArrowLeft");
  assert.equal(await loc(".dial strong").textContent(), "40");
  const ring = await loc(".dial").boundingBox();
  await page.mouse.move(ring.x + ring.width * 0.92, ring.y + ring.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(
    ring.x + ring.width * 0.5,
    ring.y + ring.height * 0.94,
    { steps: 8 },
  );
  await page.mouse.up();
  assert.equal(await loc(".dial strong").textContent(), "30");
  await click("60 min");
  assert(await page.getByLabel("Add five minutes").isDisabled());
  await page.getByLabel("Study time in minutes").press("Home");
  assert(await page.getByLabel("Subtract five minutes").isDisabled());
  await click("15 min");
  await click("25 min");
  await ready();
  await page.getByLabel("How time is used").click();
  await loc("dialog[open]").waitFor();
  await page.keyboard.press("Escape");
  await click("Change topic");
  await loc(".option").evaluateAll((nodes) =>
    nodes
      .sort((a, b) => b.textContent.length - a.textContent.length)[0]
      .click(),
  );
  await ready();
  await fit(390);
  await shot("long");
  await fit(1440);
  await click("Change topic");
  await loc("dialog .option").nth(1).click();
  await ready();
  await loc("#performance button").first().click();
  await loc("dialog .preview").waitFor();
  await loc("#close").click();
  await click("Change topic");
  await loc("dialog .option").first().click();
  await ready();
  assert.equal((await api("history")).total, 0);
  await page.route(
    "**/dashboard/preview",
    (r) => r.fulfill({ status: 503, json: { detail: "Temporary failure" } }),
    { times: 1 },
  );
  await click("15 min");
  await click("Try again");
  await ready();
  await click("Preview session");
  await loc("dialog .preview").waitFor();
  let firstKey;
  await page.route("**/dashboard/start", async (r) => {
    const id = r.request().postDataJSON().requestId;
    if (!firstKey) {
      firstKey = id;
      await r.fetch();
      await r.abort();
    } else {
      assert.equal(firstKey, id);
      await r.continue();
    }
  });
  await loc("dialog .primary").evaluate((b) => {
    b.click();
    b.click();
  });
  await page.waitForURL(/#attempt\//);
  const token = page.url().split("/").at(-1);
  assert.equal((await api("history")).total, 1);
  assert.equal((await api("attempt/" + token)).questions.length, 6);
  await page.goto(url);
  await loc(".resumeRow").click();
  await page.waitForURL(/#attempt\//);
  assert(page.url().endsWith(token));
  await api("attempt/" + token + "/submit?revision=0", {});
  await page.goto(url);
  await ready();
  await shot("returning");
  for (const [name, hash] of [
    ["Practice", "practice"],
    ["Revision", "revision"],
    ["Mock tests", "exam"],
    ["Details", "performance"],
    ["Study plan", "study-plan"],
    ["AI assistant", "assistant"],
    ["Explorer", "library"],
    ["Mistakes", "mistakes"],
    ["Attempt history", "history"],
  ]) {
    await click(name);
    await page.waitForURL("**/#" + hash);
    await page.goto(url);
    await loc(".jeeDash").waitFor();
  }
  await loc(".profile").click();
  await page.waitForURL("**/#settings");
  assert.deepEqual(errors, []);
  console.log("Dashboard checks passed");
} catch (e) {
  console.log(errors);
  await shot("failure");
  throw e;
} finally {
  await browser.close();
}
