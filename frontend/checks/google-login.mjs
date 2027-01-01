import { installGoogleFixture } from "./google-fixture.mjs";
// Synthetic GIS callback. Only the browser uses fixtures, never the deployed API.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";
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
try {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  page.setDefaultTimeout(8000);
  await installGoogleFixture(page);
  let links = 0;
  await page.route("**/account/google", async (r) => {
    if (r.request().method() === "GET") return r.continue();
    const body = r.request().postDataJSON();
    assert.equal(body.credential, "fixture");
    links++;
    if (!body.current_password)
      return r.fulfill({ json: { link_email: "student@example.org" } });
    return r.fulfill({ json: { username: "student@example.org" } });
  });
  const sdkRequest = page.waitForRequest(
    "https://accounts.google.com/gsi/client",
  );
  await page.goto(origin + "/learn/?test=private#account");
  const google = page.getByText("Continue with Google", { exact: true });
  await google.waitFor();
  assert.equal(await (await sdkRequest).headerValue("referer"), origin + "/");
  const policy = page.locator('meta[name="referrer"]');
  assert.equal(await policy.getAttribute("content"), "strict-origin");
  for (const width of [1376, 390, 320]) {
    await page.setViewportSize({ width, height: 810 });
    await page.waitForTimeout(220);
    const box = await google.boundingBox();
    assert.ok(box.x >= 0 && box.x + box.width <= width && box.width > 180);
  }
  await page.getByText("Forgot password?", { exact: true }).click();
  await page.waitForFunction(
    () =>
      document.querySelector('meta[name="referrer"]')?.content ===
      "no-referrer",
  );
  await page.locator("#swap").click();
  await google.waitFor();
  assert.equal(await policy.getAttribute("content"), "strict-origin");
  await page.locator("#swap").click();
  await google.click();
  await page.getByText("Link Google", { exact: true }).waitFor();
  await page.locator("#pw").fill("only fictional test data");
  await page.getByText("Link and sign in", { exact: true }).click();
  await page.waitForURL(/#setup$/);
  await page.waitForFunction(
    () =>
      document.querySelector('meta[name="referrer"]')?.content ===
      "no-referrer",
  );
  assert.equal(links, 2);
  console.log(
    "Google button resize, registration link prompt and onboarding handoff OK",
  );
} finally {
  await browser.close();
}
