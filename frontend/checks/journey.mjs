import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
if (!process.env.JEE_ISOLATED) throw Error("Use isolated_smoke.py --journey");
const out = process.env.CAPTURE || "./captures";
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ ...(process.env.CHROMIUM_PATH ? {executablePath:process.env.CHROMIUM_PATH} : {channel:"chrome"}), headless: true });
const context = await browser.newContext(),
  p = await context.newPage(),
  host = process.env.TEST_HOST + "/learn/",
  errors = [];
p.setDefaultTimeout(16000);
p.on("pageerror", (e) => {
  errors.push(e.message);
  console.error(e.message);
});
p.on("response", (r) => {
  if (r.status() >= 400)
    console.log(
      "HTTP",
      r.status(),
      new URL(r.url()).pathname.split("/").slice(0, 5).join("/"),
    );
});
const go = async (route) => {
  console.log("page", route);
  await p.goto(host + "#" + route);
};
const click = (s) => p.getByText(s, { exact: true }).first().click();
async function fit(name) {
  for (const width of [320, 390, 768, 1366, 1440]) {
    await p.setViewportSize({ width, height: 830 });
    await p.waitForTimeout(85);
    if (
      await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)
    )
      errors.push(name + " overflow " + width);
    if (["question","mock"].includes(name)&&width<=390){
      const left=await p.locator('.mediaPan img').first().evaluate(el=>el.getBoundingClientRect().left-el.closest('.mediaPan').getBoundingClientRect().left)
      assert(left>=-1&&left<32,'Question image offset '+left)
    }
    if ([390, 1366].includes(width))
      await p.screenshot({ path: out + "/" + name + width + ".png" });
  }
}
try {
  await p.goto(host);
  const home = p.frameLocator("iframe");
  await home.locator("#quiz button").first().waitFor();
  await fit("home");
  await home.getByText("Get started", { exact: true }).click();
  await p.locator("#pw").waitFor();
  await fit("login");
  if (process.env.ACCOUNT_FLOW) {
    const name = "student_" + randomBytes(4).toString("hex"),
      pass = randomBytes(15).toString("hex");
    await p.locator("#swap").click();
    await p.locator("#name").fill(name);
    await p.locator("#pw").fill(pass);
    await p.locator(".submit").click();
    await p.waitForURL(/#setup/);
    await click("Skip for now");
    await click("Confirm plan");
    await click("Continue");
    await p.waitForURL(/#dashboard/);
    await go("account");
    await p.locator("input[name=current_password]").fill(pass);
    await click("Generate recovery code");
    const status = p
      .locator("form [role=status]")
      .filter({ hasText: "single-use code privately" });
    await status.waitFor();
    const code = (await status.innerText()).split(" ").at(-1);
    await click("Sign out");
    await p.locator("#pw").waitFor();
    await click("Forgot password?");
    const updated = randomBytes(16).toString("hex");
    await p.locator("#name").fill(name);
    await p.locator("#code").fill(code);
    await p.locator("#pw").fill(updated);
    await p.locator(".submit").click();
    await p.getByText("Password updated. Please log in.").waitFor();
    await p.locator("#name").fill(name);
    await p.locator("#pw").fill(updated);
    await p.locator(".submit").click();
    await p.waitForURL(/#dashboard/);
    console.log("Account registration and login OK");
  } else {
    await click("Continue as guest");
    const choices = p.locator(".jeeCards .choice");
    await choices.first().waitFor();
    await fit("setup");
    await choices.nth(1).click();
    await click("Continue");
    await click("Back");
    assert.equal(await choices.nth(1).getAttribute("aria-pressed"), "true");
    await click("Continue");
    await choices.nth(3).click();
    await click("Continue");
    await choices.nth(1).click();
    await click("Review my plan");
    await click("Confirm plan");
    await click("Continue");
    await p.waitForURL(/#dashboard/);
  }
  await p.locator(".jeeDash #presets").waitFor();
  await fit("dashboard");
  for (const route of [
    "performance",
    "study-plan",
    "settings",
    "history",
    "mistakes",
    "revision",
    "assistant",
    "practice",
    "exam",
  ]) {
    await go(route);
    await p.locator("h1:visible").first().waitFor();await p.waitForTimeout(370);
    await fit(route);
  }
  await go("library");
  await p
    .locator("article .question img")
    .first()
    .evaluate((i) => i.decode());
  await fit("explorer");
  await p.keyboard.press("/");
  await p.getByLabel("Search questions").fill("2025");
  await p.waitForTimeout(800);
  await p
    .locator("article .meta small")
    .first()
    .filter({ hasText: "2025" })
    .waitFor();
  const compact = await p.locator("#filters").isVisible();
  if (compact) await p.locator("#filters").click();
  await p.getByText("Multiple choice", { exact: true }).click();
  if (compact) await p.locator("#apply").click();
  await p.locator("article .meta").first().filter({ hasText: "MCQ" }).waitFor();
  await p.locator("article .save").first().click();
  await p.locator("article .save[aria-pressed=true]").first().waitFor();
  await p.locator("#saved").click();
  await p.locator("article .save[aria-pressed=true]").first().waitFor();
  await p.reload();
  await p.locator("article .save[aria-pressed=true]").first().waitFor();
  await p.locator("article .add").first().click();
  await p.locator("#set").click();
  await click("Start practice");
  await p.locator(".choice").first().click();
  await p.getByText("Saved", { exact: true }).waitFor();
  assert.equal(await p.locator("button.image").count(), 1);
  await fit("question");
  await p.getByLabel("Pause session").click();
  await click("Resume practice");
  await click("Flag");
  await p.getByText("Saved", { exact: true }).waitFor();
  const second = await p.context().newPage();
  await second.goto(p.url());
  await second.getByText("Remove flag", { exact: true }).waitFor();
  await second.close();
  await p.reload();
  await p.locator(".choice[aria-pressed=true]").waitFor();
  await click("Get a hint");
  await click("Scratchpad");
  await p.locator(".roomDialog textarea").fill("Check units");
  await click("Save notes & work");
  await p.getByText("Notes saved").waitFor();
  await p.keyboard.press("Escape");
  await click("Open study assistant");
  await p.getByText("Back to session",{exact:true}).waitFor();
  await click("Show steps");
  await p.locator("#messages .reply").first().waitFor();
  await p.locator(".bubble").first().waitFor();
  await fit("sidechat");
  await click("Copy to scratchpad");
  await p.getByText("Copied. Save notes & work to keep it.").waitFor();
  await click("Save notes & work");
  await p.getByText("Notes saved").waitFor();
  await p.locator("#work .tabs button").first().click();
  await click("Back to session");
  await p.locator(".choice[aria-pressed=true]").waitFor();
  await click("Check answer");
  await p.locator(".subjectReport").waitFor();
  await fit("results");
  await go("mistakes");
  await p
    .locator(".journal .detail textarea, .journal .detail .empty h2")
    .first()
    .waitFor();
  const note = p.locator(".journal textarea");
  if (await note.count()) {
    await note.fill("Recheck the sign");
    await p
      .locator(".journal .noteHead small")
      .filter({ hasText: "Saved" })
      .waitFor();
    await p.reload();
    await note.waitFor();
    assert.equal(await note.inputValue(), "Recheck the sign");
    await fit("reflection");
  }
  await go("exam");
  await click("Start 180-minute exam");
  await p.locator(".choice").first().click();
  await click("Mark for review");
  await p.getByText("Saved", { exact: true }).waitFor();
  await p.reload();
  await p.locator(".choice[aria-pressed=true]").waitFor();
  await fit("mock");
  await click("Section B");
  await p.getByLabel("Numerical answer").fill("0");
  await p.getByText("Saved", { exact: true }).waitFor();
  await p.reload();
  assert.equal(await p.getByLabel("Numerical answer").inputValue(), "0");
  await click("Clear response");
  await click("Review all subjects");
  await p.locator("dialog[open] .outline").first().click();
  await click("Instructions");
  await p.keyboard.press("Escape");
  let submits = 0;
  await p.route("**/submit?revision=*", async (route) => {
    submits++;
    await route.fetch();
    await route.abort();
  });
  await click("Submit test");
  await click("Confirm submission");
  await p.locator("#finale").waitFor();
  await p.screenshot({ path: out + "/celebration.png" });
  if (await p.locator("#fast").isVisible()) await p.locator("#fast").click();
  await p.screenshot({ path: out + "/revealed.png" });
  await p.locator("#again").click();
  await p.locator("#score").click();
  await p.locator(".subjectReport").waitFor();
  await fit("mockresult");
  await click("Replay climb");
  await p.locator(".subjectScores").first().click();
  await p.locator(".reviewBlock article").waitFor();
  assert.equal(submits, 1);
  if(process.env.ACCOUNT_FLOW){
   await p.unrouteAll({behavior:"wait"})
   const base=process.env.TEST_HOST+"/api/v1/mock/"
   const call=async(path,method="GET",data)=>{
     const r=await p.request.fetch(base+path,{method,data})
     assert(r.ok(),path+" "+r.status())
     return r.json()
   }
   const receipts=[]
   for(let j=0;j<4;j++){
     const {attempt_id:id}=await call("exams","POST")
     const draft=await call("attempt/"+id)
     const entries=draft.questions.slice(0,18+13*j).map((q,i)=>[q.record_id,q.type==="MCQ"?String(1+(i+j)%4):"0"])
     await call("exams/"+id,"PUT",{answers:Object.fromEntries(entries),revision:0,visited:entries.map((_,i)=>i),flagged:[0],position:0})
     const result=await call("attempt/"+id+"/submit?revision=1","POST")
     receipts.push({id,score:result.score})
   }
   await go("attempt/"+receipts.at(-1).id)
   await p.locator(".summit").nth(4).waitFor()
   assert.deepEqual((await p.locator(".summit b").allTextContents()).slice(1).map(Number),receipts.map(x=>x.score))
   await p.waitForTimeout(1400)
   await p.screenshot({path:out+"/trail.png",fullPage:true})
   await p.locator(".summit").nth(1).click()
   await p.waitForURL("**/#attempt/"+receipts[0].id)
   await p.locator(`.resultView[data-attempt="${receipts[0].id}"] .scoreLine b`).waitFor()
   assert.equal(await p.locator(".scoreLine b").textContent(),String(receipts[0].score))
   console.log("Five mock receipts and trail navigation OK")
  }
  console.log("Finale and recovered receipt OK");
  assert.deepEqual(errors, []);
} catch (e) {
  console.log(errors);
  if (!p.url().endsWith("#account"))
    await p.screenshot({ path: out + "/failure.png" });
  throw e;
} finally {
  await browser.close();
}
