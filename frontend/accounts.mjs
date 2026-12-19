import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
const host = process.env.TEST_HOST;
if (!process.env.JEE_ISOLATED || !/^http:\/\/127\.0\.0\.1:\d+$/.test(host))
  throw Error("Use isolated_smoke.py --accounts");
const browser = await chromium.launch({ channel: "chrome", headless: true });
const password = randomBytes(20).toString("hex");
const username = "student_123456789012345678901234";
const errors = [];
try {
  const a = await browser.newPage();
  const b = await browser.newPage({ viewport: { width: 360, height: 770 } });
  for (const p of [a, b]) {
    p.setDefaultTimeout(12000);
    p.on("pageerror", (e) => errors.push(e.message));
  }
  const click = (p, s) =>
    p.getByRole("button", { name: s, exact: true }).click();
  const fit = async (p) =>
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  const enter = async (p, register) => {
    if (register) await click(p, "Create a new account");
    await p.getByLabel("Username").fill(username);
    await p.getByLabel("Password").fill(password);
    await fit(p);
    await click(p, register ? "Create account" : "Sign in");
    await p.getByRole("button", { name: "Sign out everywhere" }).waitFor();
    await fit(p);
  };
  await a.goto(host + "/learn/");
  await a.getByRole("combobox", { name: "Type" }).selectOption("MCQ");
  await a.getByText("Practise", { exact: true }).first().click();
  await a.locator("button.choice").first().click();
  await a.getByText("Saved", { exact: true }).waitFor();
  const attempt = a.url();
  await a.locator(".identity").click();
  await enter(a, true);
  await click(a, "Import guest history");
  await click(a, "Confirm import");
  await a.getByText("Resume", { exact: true }).first().waitFor();
  await b.goto(host + "/learn/#account");
  await enter(b, false);
  await b.getByText("View history").click();
  await b.getByText("Resume", { exact: true }).first().click();
  await b.locator("button.choice[aria-pressed=true]").waitFor();
  assert.equal(b.url(), attempt);
  const response = await a.request.post(host + "/api/v1/mock/account/logout", {
    headers: { Origin: "https://other.invalid" },
  });
  assert.equal(response.status(), 403);
  await a.locator(".identity").click();
  await click(a, "Sign out everywhere");
  await a.getByRole("button", { name: "Sign in", exact: true }).waitFor();
  await b.reload();
  await b.locator(".identity").click();
  await b.getByText("Your session expired. Sign in again to resume.").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Chrome passed: guest draft, registration, import, mobile login, restored answer, origin guard, global revocation",
  );
} finally {
  await browser.close();
}
