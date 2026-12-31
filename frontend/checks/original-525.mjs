// Run through preview_smoke.py with an isolated account schema and no provider key.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import crypto from "node:crypto";
import path from "node:path";
import { readFileSync } from "node:fs";

const url = process.env.TEST_HOST;
const out = process.env.CAPTURE;
if (
  !process.env.JEE_ISOLATED ||
  !out ||
  !url ||
  !["127.0.0.1", "localhost"].includes(new URL(url).hostname)
)
  throw Error("Run this check on disposable localhost only.");
const base = url + "/api/v1/mock/";
const manifest = JSON.parse(
  readFileSync(
    new URL("../../app/original525/manifest.json", import.meta.url),
    "utf8",
  ),
);
const records = new Map(manifest.questions.map((q) => [q.rid, q]));

async function journey(width) {
  const b = await chromium.launch(
    process.env.CHROMIUM_PATH
      ? { executablePath: process.env.CHROMIUM_PATH }
      : { channel: "chrome" },
  );
  const page = await b.newPage({
    viewport: { width, height: width > 900 ? 845 : 844 },
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(16000);
  const failures = [];
  page.on("pageerror", (e) =>
    failures.push("page: " + e.message.slice(0, 110)),
  );
  page.on("response", (r) => {
    if (r.status() >= 400)
      failures.push(
        r.status() +
          " " +
          new URL(r.url()).pathname.split("/").slice(0, 5).join("/"),
      );
  });
  const wait = (ms) => page.waitForTimeout(ms);
  const shot = async (n) => {
    await wait(350);
    await page.screenshot({
      path: path.join(out, "journey-" + n + "-" + width + ".png"),
    });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
      n,
    );
  };
  const btn = (name) => page.getByRole("button", { name, exact: true }).first();
  const goto = async (r) => {
    await page.goto(url + "/learn/#" + r);
    await page.reload({ waitUntil: "networkidle" });
  };
  const api = async (method, key, data) => {
    const response = await page.request[method](base + key, { data });
    assert(response.ok(), key + " " + response.status());
    return response.json();
  };
  const get = (key) => api("get", key);
  const session = async () => {
    await page.waitForURL(/#attempt\//);
    return "attempt/" + page.url().split("#attempt/")[1].split("/")[0];
  };
  try {
    assert.equal(
      (await (await page.request.get(url + "/healthz")).json()).records,
      525,
    );
    assert.equal((await page.request.get(url + "/readyz")).status(), 200);
    await page.goto(url + "/learn/#dashboard", { waitUntil: "networkidle" });
    const user = {
      username: "Synthetic" + crypto.randomBytes(5).toString("hex"),
      password: crypto.randomBytes(18).toString("hex"),
    };
    await api("post", "account/register", user);
    let level = width < 650 ? "12" : "11";
    await api("put", "profile", {
      ...(await get("profile")),
      level,
      minutes: 25,
      subjects: ["Physics", "Chemistry"],
      onboarded: true,
      preferred_name: "Sam",
      display_name: "Sam",
      reduced_motion: true,
    });
    await goto("library");
    const input = page.getByLabel("Search questions");
    await btn("Projectile motion").click();
    const results = page.locator("article .question strong");
    await results.filter({hasText:"Projectile motion and delayed braking"}).first().waitFor();
    assert.equal(await results.count(), 1);
    await shot("search");
    await input.fill("Brownian motion");
    await input.press("Enter");
    await page.getByText(/No practice question matches/).waitFor();
    assert.equal(await results.count(), 0);
    await btn("No results · Reset search").click();
    await page.getByRole("status").filter({hasText:"150 questions"}).first().waitFor();
    await btn("Limiting reagent").click();
    await results.filter({hasText:"Limiting reagent and carbonate purity"}).first().waitFor();
    console.log("PASS concept search, missing topic, reset and chemistry result at", width);
    await goto("dashboard");
    await btn("Preview session").waitFor();
    await shot("dashboard");
    await btn("Preview session").click();
    await page.getByText(/2020–2026/).first().waitFor();
    await shot("plan");
    await btn("Start session").click();
    const first = await session();
    const sessionData = await get(first);
    assert.equal(sessionData.questions.length, 10);
    for (const q of sessionData.questions) {
      const row = records.get(q.record_id);
      assert.equal(row.stage, level);
      assert.equal(row.section, "practice");
      assert(["Physics", "Chemistry"].includes(row.subject));
      assert.equal(q.prompt.stem, row.stem);
      assert.deepEqual(q.prompt.choices, row.choices);
    }
    let id = sessionData.questions[0].record_id;
    const row = records.get(id);
    await btn("Get a hint").click();
    await page
      .getByText(/question · /i)
      .first()
      .waitFor();
    const answer =
      row.kind === "MCQ"
        ? row.key === "1"
          ? "2"
          : "1"
        : (+row.key + 1).toString();
    if (row.kind === "MCQ")
      await page
        .locator(".answerGrid .choice")
        .nth(+answer - 1)
        .click();
    else await page.getByLabel("Numerical answer").fill(answer);
    await btn("Flag").click();
    await shot("practice");
    await btn("Save & next").click();
    await page.getByText("Saved", { exact: true }).first().waitFor();
    assert.equal((await get(first)).answers[id], answer);
    await page.reload({ waitUntil: "networkidle" });
    await btn("End session").click();
    await btn("Confirm submission").click();
    for (let n = 0; n < 15 && !(await get(first)).result; n++) await wait(500);
    assert.equal((await get(first)).result.score, -1);
    await page.locator(".subjectReport").waitFor();
    await shot("score");
    await goto("mistakes");
    assert.equal((await get("mistakes")).total, 1);
    await shot("notebook");
    await goto("revision");
    assert.equal((await get("planner")).tasks.length, 3);
    await shot("revision");
    console.log(
      "PASS dashboard to class",
      level,
      "practice, hint, flag, autosave, reload, grade, notebook and revision",
    );
    await goto("coach/feedback/" + first.split("/")[1]);
    await page.getByRole("link", {name: /Review chapter concepts/}).first().click();
    await page.locator(".lessonBrowser[open]").waitFor();
    assert(page.url().endsWith("#coach/review/" + row.cid));
    const catalog = (await get("assistant/capabilities")).catalog;
    const wanted = catalog.filter((c) => c.chapterId === String(row.cid)).map((c) => c.topic).sort();
    assert.deepEqual((await page.locator(".topics button").allTextContents()).sort(), wanted);
    await goto("coach");
    await page.getByText("Browse 92 topics", {exact:true}).click();
    await page.getByLabel("Filter by subject").selectOption("Chemistry");
    await page.getByLabel("Find a lesson").fill("coordination");
    const topic = page.locator(".topics button");
    await topic.filter({hasText:"coordination number"}).waitFor();
    assert.equal(await topic.count(), 1);
    const loaded = page.waitForRequest(r => r.url().endsWith("/assistant/mentor") && r.method() === "POST");
    await topic.click();
    assert.equal((await loaded).postDataJSON().generate_from_card, false);
    await page.getByRole("heading", { name: /^coordination number$/i }).waitFor();
    await btn("Preview chapter practice").click();
    await page.locator(".lessonPlan").waitFor();
    await shot("lesson-plan");
    await btn("Start session").click();
    const chapterSession = await get(await session());
    assert(chapterSession.questions.length > 0);
    for (const q of chapterSession.questions) {
      const exercise = records.get(q.record_id);
      assert.equal(exercise.cid, 46);
      assert.equal(exercise.section, "practice");
    }
    // Advertise the opt-in to the browser while the local API has no provider key.
    // This simulates the provider becoming unavailable after the page loads.
    const capabilities = base + "assistant/capabilities";
    const local = await get("assistant/capabilities");
    assert.equal(local.external_generation, false);
    await page.route(capabilities, (route) =>
      route.fulfill({ json: { ...local, external_generation: true } }),
    );
    await goto("coach");
    const field = page.getByPlaceholder("Explain inertia");
    const optIn = page.getByRole("checkbox", { name: "Generate with Groq" });
    assert.equal(await optIn.isChecked(), false);
    await optIn.check();
    await field.fill("Explain coordination number");
    const unavailable = page.waitForResponse(
      (r) => r.url() === base + "assistant/mentor" && r.request().method() === "POST",
    );
    await btn("Explain concept").click();
    const response = await unavailable;
    assert.equal(response.request().postDataJSON().generate_from_card, true);
    assert.equal((await response.json()).tutor.status, "unconfigured");
    await page.getByText(/Extra explanation unavailable/).waitFor();
    await page.getByText(/6 donor atoms/).first().waitFor();
    assert.equal(await page.getByText(/AI-generated/).count(), 0);
    await optIn.uncheck();
    await page.unroute(capabilities);
    console.log("PASS opt-in and original chemistry example during provider outage", width);
    await field.fill("Can you explain grignarrd?");
    await btn("Explain concept").click();
    await btn("grignard reagents and water").click();
    await page.getByRole("heading", {name:/^grignard reagents and water$/i}).waitFor();
    console.log("PASS mistake to lesson, search, preview, chapter practice and typo recovery",width);
    await field.fill("Explain inertia");
    await btn("Explain concept").click();
    await page.getByRole("heading", { name: /^inertia$/i }).waitFor();
    await shot("mentor");
    assert(
      (await page.locator("body").innerText()).includes(
        "JEE Sense original study card",
      ),
    );
    await goto("exam");
    await btn("Start 180-minute exam").click();
    const mock = await session();
    const data = await get(mock);
    assert.equal(data.questions.length, 75);
    const q = data.questions[0];
    assert.equal(records.get(q.record_id).section, "mock-1");
    await page
      .locator(".answerGrid .choice")
      .nth(+records.get(q.record_id).key - 1)
      .click();
    await btn("Save & next").click();
    await page.getByText("Saved", { exact: true }).first().waitFor();
    await shot("mock");
    assert((await get(mock)).answers[q.record_id]);
    await page.reload({ waitUntil: "networkidle" });
    await btn("Submit test").click();
    await btn("Confirm submission").click();
    for (let n = 0; n < 14 && !(await get(mock)).result; n++) await wait(600);
    assert.equal((await get(mock)).result.score, 4);
    await page.locator("#score, .subjectReport").first().waitFor();
    await wait(1400);
    await shot("mockscore");
    if (await page.locator("#score").isVisible())
      await page.locator("#score").click();
    await page.locator(".subjectReport").waitFor();
    assert.match(await page.locator(".scoreLine").innerText(), /4\s*\/\s*300/);
    await shot("breakdown");
    await btn("Review answers").click();
    await page.locator(".reviewBlock .solution").first().waitFor();
    assert(
      (
        await page.locator(".reviewBlock .solution").first().innerText()
      ).includes("Worked solution"),
    );
    await wait(650);
    await shot("review");
    console.log("PASS mock breakdown in React, review and worked solution");
    await api("post", "account/logout", {});
    await api("post", "account/login", user);
    await goto("performance");
    assert.equal((await get("profile")).level, level);
    assert.equal((await get(mock)).result.score, 4);
    assert.equal((await get(first)).result.score, -1);
    assert.equal((await get("exams/config")).rotation.number, 2);
    await page
      .getByRole("heading", { name: "Performance", exact: true })
      .waitFor();
    await shot("performance");
    console.log(
      "PASS signed-in mentor, mock autosave, submit, +4 / 300, logout, login, resume history and mock rotation",
    );
    assert.deepEqual(failures, []);
  } catch (e) {
    console.log(
      failures,
      (await page.locator("body").ariaSnapshot()).slice(-1000),
    );
    await page.screenshot({
      path: path.join(out, "failure-" + width + ".png"),
    });
    throw e;
  } finally {
    await b.close();
  }
}

for (const width of [1366, 390]) await journey(width);
