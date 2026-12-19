import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
const host = process.env.TEST_HOST || "http://127.0.0.1:18777";
if (!process.env.JEE_ISOLATED) throw Error("Run via isolated_smoke.py");
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const context = await browser.newContext({
    viewport: { width: 1360, height: 900 },
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(14000);
  const text = (s) => page.getByText(s, { exact: true }).first();
  const click = (s) => text(s).click();
  const fit = async () =>
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  const shot = async (name) => {
    if (process.env.CAPTURE)
      await page.screenshot({
        path: process.env.CAPTURE + "/" + name + ".png",
      });
  };
  await page.goto(host + "/");
  await text("Practise").waitFor();
  await page
    .locator("article img")
    .first()
    .evaluate((i) => i.decode());
  await fit();
  await shot("library");
  const selector=page.getByRole("combobox",{name:"Search mode"});
  await page.getByRole("searchbox").fill("half life of a first order reaction");
  await text("Hybrid · up to 50 related questions").waitFor();
  await page.locator("article img").first().evaluate(i=>i.decode());
  await selector.selectOption("bm25");
  await text("Keywords · most relevant first").waitFor();
  await selector.selectOption("semantic");
  await text("Similar meaning · up to 50 related questions").waitFor();
  await page.setViewportSize({width:360,height:800});
  await fit();
  await selector.selectOption("exact");
  await text("All words or ID · newest first").waitFor();
  await click("Clear filters");
  await page.setViewportSize({width:1360,height:900});
  await text("Newest papers first").waitFor();
  assert.equal(await selector.inputValue(),"auto");
  console.log("Ranked modes, small screen layout and reset passed");
  await click("Performance");
  await text("See how your practice adds up").waitFor();
  await click("Question bank");
  await text("Practise").waitFor();
  await page
    .getByRole("button", { name: /Physics/ })
    .first()
    .click();
  await page.getByRole("combobox", { name: "Year" }).selectOption("2026");
  await page.getByRole("combobox", { name: "Type" }).selectOption("MCQ");
  await page.getByRole("combobox", { name: "Chapter" }).selectOption("25");
  await page.getByRole("searchbox").fill("294f1bfcecbdcdc0-Q032");
  await page.waitForFunction(
    () =>
      document.querySelectorAll("article").length === 1 &&
      document.body.innerText.includes("Electrostatics"),
  );
  await page
    .getByRole("button", { name: /Enlarge/ })
    .first()
    .click();
  await page.getByRole("button", { name: "Close image" }).click();
  await click("Practise");
  await text("1").waitFor();
  await page.context().setOffline(true);
  await click("1");
  await text("Retry").waitFor();
  await page.context().setOffline(false);
  await text("Saved").waitFor();
  await page.reload();
  await page.locator("button.choice[aria-pressed=true]").waitFor();
  const second = await page.context().newPage();
  await second.goto(page.url());
  await second.locator("button.choice[aria-pressed=true]").waitFor();
  await click("3");
  await text("Saved").waitFor();
  await second.locator("button.choice").last().click();
  await second.getByText("Reload", { exact: true }).waitFor();
  await second.close();
  await click("Submit");
  await text("Score -1 / 4").waitFor();
  await page.locator("article label select").selectOption("reading");
  await page.waitForFunction(() =>
    document.body.innerText.includes("Mark the requested"),
  );
  await page.reload();
  await text("Worked solution · AI checked").waitFor();
  assert.equal(
    await page.locator("article label select").inputValue(),
    "reading",
  );
  await click("Performance");
  await text("More data needed").waitFor();
  await text("Misread the question").waitFor();
  await page
    .getByRole("link", { name: "Find Electrostatics questions" })
    .click();
  await text("Practise").waitFor();
  assert.equal(
    await page.getByLabel("Chapter", { exact: true }).inputValue(),
    "25",
  );
  await click("Assistant");
  await click("Where am I weak?");
  await page.getByText(/0 of 1 correct/).first().waitFor();
  await click("Plan my revision");
  await text("Begin review").waitFor();
  await page.setViewportSize({width:360,height:800});
  await click("Find questions on rotational motion");
  await text("Try this question").waitFor();
  await page.locator("article img").first().evaluate(img => img.decode());
  await fit();
  await page.setViewportSize({width:1360,height:900});
  await click("Revision");
  await page.getByRole("button", { name: /Ready/ }).waitFor();
  await text("Try a fresh question").waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await fit();
  await click("Try a fresh question");
  await text("Submit").waitFor();
  await click("Revision");
  await page.getByText(/1 unfinished/).waitFor();
  await fit();
  await page.setViewportSize({ width: 1360, height: 900 });
  await click("Start");
  await text("Guided practice").waitFor();
  await click("History");
  await text("Resume").waitFor();
  console.log(
    "Library, filters, preview, saved response, report, reflection, revision and history passed",
  );
  await page.setViewportSize({ width: 390, height: 844 });
  await click("Practice & exams");
  await text("View exam details").waitFor();
  await fit();
  await shot("practice");
  await click("View exam details");
  const helper = await context.newPage();
  await helper.goto(host + "/#assistant");
  await helper.getByText("Plan my revision").click();
  await helper.getByText("Resume check").waitFor();
  await click("Start 180-minute exam");
  await helper.getByText(/Study help is paused/).waitFor();
  assert.equal(await helper.getByText("Resume check").count(), 0);
  await helper.getByText("Where am I weak?").click();
  await helper.getByRole("alert").waitFor();
  await helper.close();
  await text("Question 1 of 75").waitFor();
  await fit();
  await click("2");
  await click("Mark for review");
  await page
    .getByRole("button", { name: "Question 21 blank", exact: true })
    .click();
  await page.getByLabel("Numerical answer").fill("-13");
  await text("Saved").waitFor();
  await page.reload();
  await text("Question 21 of 75").waitFor();
  assert.equal(await page.getByLabel("Numerical answer").inputValue(), "-13");
  await fit();
  await shot("mobile");
  await click("Clear");
  await text("Saved").waitFor();
  await page.setViewportSize({ width: 1360, height: 900 });
  await page
    .getByRole("button", { name: "Question 1 answered flagged", exact: true })
    .click();
  await text("Saved").waitFor();
  await shot("exam");
  await click("Submit");
  await click("Confirm submission");
  await page.locator("h1").filter({ hasText: "Score" }).waitFor();
  await text("Flagged").click();
  await text("Printed answer 2")
    .or(page.getByText(/^Printed answer/))
    .first()
    .waitFor();
  console.log("Timed exam, navigation, flag, reload, clear and scoring passed");
  await click("Practice & exams");
  await page.locator(".cards button").nth(1).click();
  await text("Question 1 of 30").waitFor();
  await click("Submit");
  await click("Confirm submission");
  await text("Score 0 / 120").waitFor();
  await click("Practice & exams");
  await page.locator(".cards button").last().click();
  await text("Question 1 of 75").waitFor();
  assert.equal(await page.getByRole("timer").count(), 0);
  await click("Question bank");
  await text("Practise").waitFor();
  await page.getByRole("button", { name: "Next page" }).click();
  await page.getByText(/Page 2 of/).waitFor();
  await click("Performance");
  await text("Recent sessions").waitFor();
  await page.getByLabel("Time period").selectOption("7");
  await text("Recent sessions").waitFor();
  await page.getByLabel("Progress measure").selectOption("Timed scores");
  await text("Review exam").waitFor();
  await page.getByLabel("Filter chapter performance").selectOption("Physics");
  await fit();
  await shot("studentPerformance");
  await page.setViewportSize({ width: 360, height: 740 });
  await fit();
  await shot("studentMobile");
  assert(
    await page
      .locator(".tick span")
      .evaluateAll(
        (nodes) =>
          nodes.length === 6 && nodes.every((n) => n.clientHeight < 24),
      ),
  );
  await page.getByLabel("Progress measure").selectOption("Daily accuracy");
  await page
    .getByRole("button", { name: /correct.*skipped/ })
    .first()
    .click();
  await fit();
  await page.getByLabel("Progress measure").selectOption("Timed scores");
  await text("Review exam").click();
  await page.locator("h1").filter({ hasText: "Score" }).waitFor();
  await click("Question bank");
  await text("Practise").waitFor();
  console.log(
    "Dashboard empty state, sample sizes, chapter link, time filters and report links passed",
  );
  await shot("narrow");
  await fit();
  await page.getByRole("searchbox").fill("nosuchquestionxx");
  await page.getByText(/No matching questions/).waitFor();
  await click("Clear filters");
  await text("Practise").waitFor();
  await fit();
  console.log(
    "Offline recovery, stale tab, 75 untimed, empty search and 360px layout passed",
  );
  assert.deepEqual(errors, []);
  console.log("Untimed mock and pagination passed");
} finally {
  await browser.close();
}
