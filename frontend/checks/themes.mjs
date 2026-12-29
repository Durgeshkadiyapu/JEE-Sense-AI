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
p.setDefaultTimeout(16000);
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
  const go = async (route, selector) => {
    await p.goto(origin + "/learn/#" + route);
    await ready(selector);
    await p.waitForTimeout(110);
  };
  const routes = {
    dashboard: ".jeeDash #presets",
    library: "article .question img",
    practice: ".roomGrid",
    assistant: ".mentor header",
    coach: ".desk",
    exam: ".examCover",
    results: ".scoreLine",
    performance: ".spaceContent h1",
    mistakes: ".journal .book",
    revision: ".folio h1",
    settings: ".page .tabs",
    history: ".folio h1",
    "study-plan": ".daily",
    account: ".account-card",
  };
  function audit() {
    const out = new Set();
    function L(c) {
      const v = c
        .slice(0, 3)
        .map((x) => x / 255)
        .map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
      return 0.05 + v[0] * 0.2126 + v[1] * 0.7152 + v[2] * 0.0722;
    }
    function color(v) {
      return v.match(/[\d.]+/g)?.map(Number) || [];
    }
    function check(root) {
      for (const e of root.querySelectorAll("*")) {
        if (e.shadowRoot) check(e.shadowRoot);
        if (
          !e.getClientRects().length ||
          !Array.from(e.childNodes).some(
            (t) => t.nodeType === 3 && t.textContent.trim(),
          ) ||
          e.disabled ||
          ["OPTION", "SVG", "STYLE", "SCRIPT"].includes(e.tagName)
        )
          continue;
        const st = getComputedStyle(e),
          fg = L(color(st.color));
        let bg,
          el = e;
        while (el) {
          const s = getComputedStyle(el);
          if (s.opacity < 0.9 || s.visibility === "hidden") break;
          const c = color(s.backgroundColor);
          if (c.length === 3 || c[3] === 1) {
            bg = L(c);
            break;
          }
          if (s.backgroundImage !== "none") break;
          // The moving yellow selection is painted by a sibling behind the link.
          if (el.matches(".workspaceLink[aria-current]")) {
            const marker = el.closest(".workspace[data-marker]")?.querySelector(".railMarker");
            const rect = marker?.getBoundingClientRect();
            const label = e.getBoundingClientRect();
            if (rect && rect.width > 0 && rect.top <= label.top && rect.bottom >= label.bottom &&
                rect.left <= label.left && rect.right >= label.right) {
              el = marker;
              continue;
            }
          }
          el = el.parentElement || el.getRootNode().host;
        }
        const ratio = Math.max(fg / bg, bg / fg);
        if (
          ratio <
          (parseFloat(st.fontSize) >= 24 ||
          (parseFloat(st.fontSize) >= 18.67 && +st.fontWeight >= 700)
            ? 3
            : 4.5)
        )
          out.add(
            el.className +
              "/" +
              st.color +
              "/" +
              e.localName +
              "." +
              String(e.className).slice(0, 20) +
              ":" +
              ratio.toFixed(1) +
              " " +
              e.textContent.trim().slice(0, 13),
          );
      }
    }
    check(document);
    return {
      width: document.documentElement.scrollWidth - innerWidth,
      low: [...out].slice(0, 14),
    };
  }
  async function settings(label) {
    await go("settings", ".page .tabs");
    await click("Appearance");
    if (label === "Follow device theme")
      await p.getByRole("switch", { name: label }).click();
    else await click(label);
    await p
      .locator("#saved")
      .filter({ hasText: /^Saved$/ })
      .waitFor();
    await p.waitForTimeout(400);
  }
  if (process.argv.includes("--guest")) {
    for (const [mode, label] of Object.entries({
      dark: "Night",
      light: "Cream",
      mint: "Mint",
    })) {
      if (process.env.ONLY && mode !== process.env.ONLY) continue;
      await settings(label);
      await shot(mode + "-appearance");
      await p.reload();
      await ready(".page .tabs");
      assert.equal(await p.locator("html").getAttribute("data-theme"), mode);
      for (const width of [1366, 390]) {
        await p.setViewportSize({ width, height: 830 });
        await go("home", "iframe.landing");
        await p.frameLocator("iframe").locator("#quiz").waitFor();
        await p.waitForTimeout(220);
        await shot(mode + "-home" + width);
      }
      await p.setViewportSize({ width: 1366, height: 830 });

      for (const [route, selector] of [
        ["account", "#pw"],
        ["setup", ".jeeCards .choice"],
      ]) {
        await go(route, selector);
        for (const width of [1366, 390, 320, 768]) {
          await p.setViewportSize({ width, height: 830 });
          await p.waitForTimeout(200);
          const r = await p.evaluate(audit);
          if (r.width > 1) errors.push([mode, route, width, r.width]);
          if (width === 1366) console.log(mode, route, r.low);
          if (width === 1366 || width === 390)
            await shot(
              mode + "-" + (route === "account" ? "login" : "setup") + width,
            );
        }
        await p.setViewportSize({ width: 1366, height: 830 });
      }
    }
  } else if (process.argv.includes("--scale")) {
    for (const scale of [115, 200]) {
      await go("settings", ".page .tabs");
      await click("Appearance");
      await loc(".page input[type=range]").fill(String(scale));
      await p.waitForFunction(
        (s) => document.documentElement.style.fontSize === s + "%",
        scale,
      );
      for (const [route, selector] of Object.entries(routes)) {
        if (
          ["coach", "account", "results", "mistakes", "assistant"].includes(
            route,
          )
        )
          continue;
        await go(route, selector);
        for (const width of [1366, 390, 320]) {
          await p.setViewportSize({ width, height: 830 });
          await p.waitForTimeout(100);
          const r = await p.evaluate(audit);
          if (r.width > 1) errors.push([scale, route, width, r.width]);
          if (scale === 200 && width !== 320)
            await shot("big-" + route + width);
        }
        await p.setViewportSize({ width: 1366, height: 830 });
      }
      console.log(scale, "done");
    }
  } else {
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

    const selected = process.env.ONLY;
    if (selected)
      await settings({ dark: "Night", light: "Cream", mint: "Mint" }[selected]);
    await go("coach", ".desk");
    await click("Plan a session");
    await loc(".desk select").selectOption("Physics");
    await click("Suggest a session");
    await click("Start session");
    await ready(".choice,[aria-label='Numerical answer']");
    if (selected) {
      for (const width of [1366, 390]) {
        await p.setViewportSize({ width, height: 830 });
        await p.waitForTimeout(200);
        await shot(selected + "-session" + width);
        console.log("Practice", width, await p.evaluate(audit));
      }
      await p.setViewportSize({ width: 1366, height: 830 });
    }
    if (await p.getByLabel("Numerical answer").count())
      await p.getByLabel("Numerical answer").fill("2");
    else await loc(".choice").click();
    await click("End session");
    await click("Confirm submission");
    await ready(".mentorReview");
    const attempt = p.url().split("#")[1];
    for (const [mode, label] of Object.entries({
      dark: "Night",
      light: "Cream",
      mint: "Mint",
    })) {
      if (process.env.ONLY && mode !== process.env.ONLY) continue;
      await settings(label);
      for (const width of [1366, 390]) {
        await p.setViewportSize({ width, height: 830 });
        await p
          .getByText("Appearance", { exact: true })
          .first()
          .scrollIntoViewIfNeeded();
        await shot(mode + "-appearance" + width);
      }
      await p.setViewportSize({ width: 1366, height: 830 });
      await p.reload();
      await ready(".page .tabs");
      assert.equal(await p.locator("html").getAttribute("data-theme"), mode);
      for (const width of [1366, 390]) {
        await p.setViewportSize({ width, height: 830 });
        await go("home", "iframe.landing");
        await p.frameLocator("iframe").locator("#quiz").waitFor();
        await p.waitForTimeout(220);
        await shot(mode + "-home" + width);
      }
      await p.setViewportSize({ width: 1366, height: 830 });
      for (const [route, selector] of Object.entries(routes)) {
        await go(route === "results" ? attempt : route, selector);
        for (const width of [1366, 390, 320, 768, 1171]) {
          await p.setViewportSize({ width, height: 830 });
          await p.waitForTimeout(45);
          const r = await p.evaluate(audit);
          if (r.width > 1) errors.push([mode, route, width, r.width]);
          if (width === 1366 && r.low.length)
            console.log(mode, route, JSON.stringify(r.low));
          if (width === 1366 || width === 390)
            await shot(mode + "-" + route + width);
        }
        await p.setViewportSize({ width: 1366, height: 830 });
      }
      console.log(mode, "done");
    }
    await settings("Follow device theme");
    for (const colorScheme of ["dark", "light"]) {
      await p.emulateMedia({ colorScheme });
      await p.waitForFunction(
        (mode) => document.documentElement.dataset.theme === mode,
        colorScheme === "light" ? "mint" : "dark",
      );
    }
    console.log("Device mode OK");
    for (const [mode, label] of Object.entries({
      dark: "Night",
      light: "Cream",
      mint: "Mint",
    })) {
      if (process.env.ONLY && mode !== process.env.ONLY) continue;
      await settings(label);
      await go("exam", ".examCover");
      await click("Start 180-minute exam");
      await ready(".questionPanel");
      for (const width of [1366, 390, 320, 768]) {
        await p.setViewportSize({ width, height: 830 });
        await p.waitForTimeout(230);
        const r = await p.evaluate(audit);
        if (r.width > 1) errors.push([mode, "active", width, r.width]);
        if (width === 1366) console.log(mode, "active", r.low);
        if (width === 1366 || width === 390)
          await shot(mode + "-active" + width);
      }
      await p.setViewportSize({ width: 1366, height: 830 });
      await click("Submit test");
      await click("Confirm submission");
      await ready("#finale");
      if (await loc("#fast").isVisible()) await loc("#fast").click();
      await loc("#score").click();
      await ready(".subjectReport");
    }
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
