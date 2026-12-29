// Read-only browser regression checks against a disposable local preview build.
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
  p.setDefaultTimeout(12000);
  const url = origin + "/learn/";
  const scripts = [];
  p.on("response", (r) => {
    if (r.url().endsWith(".js")) scripts.push(r);
  });
  const home = await p.goto(url);
  assert.match(home.headers()["cache-control"], /no-store/);
  await p.frameLocator(".landing").locator("#primary").waitFor();
  const entry = scripts.find((r) => r.url().includes("/assets/index-"));
  assert.match(entry.headers()["cache-control"], /immutable/);
  assert.ok((await entry.body()).length < 350000);
  assert.ok(
    !scripts.some((r) =>
      /\/(observatory|session|Explorer|SelectedDashboard)-/.test(r.url()),
    ),
  );
  assert.match(
    (await p.request.get(origin + "/api/v1/mock/profile")).headers()[
      "cache-control"
    ],
    /no-store/,
  );
  assert.match(
    (await p.request.get(url + "assets/home/app.js")).headers()[
      "cache-control"
    ],
    /no-cache/,
  );
  console.log("Entry size, deferred downloads and cache separation OK");
  await p.goto(url + "#history");
  await p.locator(".archiveGrid").waitFor();
  await p.locator(".skipStudy").focus();
  await p.keyboard.press("Enter");
  assert.equal(
    await p.evaluate(() => document.activeElement.id),
    "workspace-content",
  );
  assert.equal(p.url(), url + "#history");
  await p.route("**/assets/Explorer-*.js", (r) => r.abort(), { times: 1 });
  await p.locator('.workspace a[href="#library"]').click();
  await p.getByRole("button", { name: "Reload page" }).waitFor();
  assert.ok(await p.locator(".workspace").isVisible());
  await p.getByRole("button", { name: "Reload page" }).click();
  await p.getByLabel("Search questions").waitFor();
  console.log(
    "Keyboard skip, sidebar availability and interrupted route recovery OK",
  );
} finally {
  await browser.close();
}
