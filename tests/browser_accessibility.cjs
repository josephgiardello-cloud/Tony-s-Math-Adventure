"use strict";
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const path = require("node:path");
const { chromium } = require("playwright");
const AxeBuilder = require("@axe-core/playwright").default;

async function main() {
  const server = spawn(process.platform === "win32" ? "py" : "python3", ["-u", path.join("tests", "browser_fixture.py")],
    { cwd: path.join(__dirname, ".."), stdio: ["pipe", "pipe", "pipe"] });
  let browser;
  let stderr = "";
  let diagnostics = () => ({});
  server.stderr.on("data", data => { stderr += data; });
  try {
    const config = await new Promise((resolve, reject) => {
      let output = "";
      const timeout = setTimeout(() => reject(new Error("Fixture startup timed out: " + stderr)), 30000);
      server.once("exit", code => { clearTimeout(timeout); reject(new Error(`Fixture exited ${code}: ${stderr}`)); });
      server.stdout.on("data", data => {
        output += data;
        const line = output.split(/\r?\n/).find(text => text.startsWith('{"base"'));
        if (line) { clearTimeout(timeout); resolve(JSON.parse(line)); }
      });
    });
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const page = await context.newPage();
    const errors = [];
    const external = [];
    const pending = new Set();
    page.on("request", request => pending.add(new URL(request.url()).pathname));
    page.on("requestfinished", request => pending.delete(new URL(request.url()).pathname));
    page.on("requestfailed", request => pending.delete(new URL(request.url()).pathname));
    diagnostics = () => ({ url: page.url(), pending: [...pending], errors });
    page.on("pageerror", error => errors.push(error.message));
    await context.route("**/*", route => {
      if (!route.request().url().startsWith(config.base + "/")) {
        external.push(route.request().url());
        return route.abort();
      }
      return route.continue();
    });
    await page.goto(`${config.base}/?key=${config.key}`);
    const activate = async (target, key = "Enter") => {
      await target.focus();
      await Promise.all([page.waitForNavigation(), target.press(key)]);
    };
    const audit = async name => {
      const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      assert.deepEqual(result.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], `axe: ${name}`);
    };
    await audit("worlds");
    await page.keyboard.press("Tab");
    assert.equal(await page.locator(":focus").textContent(), "Skip to activity");
    await page.keyboard.press("Enter");
    assert.equal(await page.locator(":focus").getAttribute("id"), "main");
    await page.keyboard.press("Tab");
    assert.match(await page.locator(":focus").textContent(), /Set up reading/);
    const focusStyle = await page.locator(":focus").evaluate(el => getComputedStyle(el).outlineWidth);
    assert.equal(focusStyle, "4px", "focus must be visible");
    await page.goto(config.base + "/settings");
    await page.selectOption("#text_scale", "2");
    await page.getByLabel("High contrast", { exact: true }).check();
    await page.getByLabel("Simpler layout", { exact: false }).check();
    await page.getByLabel("Show Read aloud", { exact: false }).check();
    await page.locator("#speech_volume").fill("0.4");
    await page.locator("#speech_rate").fill("0.8");
    await activate(page.getByRole("button", { name: "Save preferences", exact: true }), "Space");
    assert.equal(await page.locator(":focus").getAttribute("id"), "feedback");
    assert.equal(await page.locator("html").evaluate(el => getComputedStyle(el).fontSize), "32px");
    await audit("preferences at 200 percent high contrast");
    await page.setViewportSize({ width: 320, height: 900 });
    const noOverflow = async label => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `horizontal page overflow: ${label}`);
    for (const route of ["/", "/academy", "/expeditions", "/parent", "/settings", "/help"]) {
      await page.goto(config.base + route);
      await noOverflow(route);
    }
    // A fake remote-only speech voice must never be selected, even after an explicit read request.
    await page.addInitScript(() => {
      window.__speechCalls = 0;
      Object.defineProperty(speechSynthesis, "getVoices", { value: () => window.__availableVoices || [{ localService: false, lang: "en-US" }] });
      Object.defineProperty(speechSynthesis, "speak", { value: utterance => {
        window.__speechCalls++;
        window.__lastSpeech = { text: utterance.text, local: utterance.voice.localService, volume: utterance.volume, rate: utterance.rate };
      } });
    });
    await page.goto(config.base + "/help");
    assert.equal(await page.evaluate(() => window.__speechCalls), 0);
    await page.getByRole("button", { name: "Read this page aloud", exact: true }).press("Enter");
    assert.match(await page.locator("#speech-status").textContent(), /No local English voice/);
    assert.equal(await page.evaluate(() => window.__speechCalls), 0);
    await page.evaluate(() => {
      window.__availableVoices = [{ localService: false, lang: "en-US" }, { localService: true, lang: "en-US" }];
      window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
    });
    await page.getByRole("button", { name: "Read this page aloud", exact: true }).press("Enter");
    assert.deepEqual(await page.evaluate(() => ({ local: window.__lastSpeech.local, volume: window.__lastSpeech.volume, rate: window.__lastSpeech.rate })), { local: true, volume: 0.4, rate: 0.8 });
    assert.equal(await page.locator("#captions").textContent(), await page.evaluate(() => window.__lastSpeech.text));
    await page.getByRole("button", { name: "Stop reading", exact: true }).press("Space");
    assert.match(await page.locator("#speech-status").textContent(), /Reading stopped/);
    await page.setViewportSize({ width: 1280, height: 900 });
    for (const sample of config.cases) {
      await page.goto(config.base + sample.url);
      await audit(sample.kind);
      if (sample.kind === "entry") {
        for (let i = 0; i < sample.entries.length; i++) await page.locator(`#entry${i}`).fill(sample.entries[i]);
      } else if (sample.kind === "select") {
        for (const index of sample.indices) await page.locator(`input[name="selected"][value="${index}"]`).press("Space");
      } else if (sample.kind === "order") {
        for (let i = 0; i < sample.cards; i++) await page.locator(`#rank${i}`).fill(String(sample.indices.includes(i) ? sample.indices.indexOf(i) + 1 : 0));
      } else if (sample.kind === "tiles") {
        if (sample.dynamic) {
          await page.locator("#columns").fill(String(sample.columns));
          await page.locator("#rows").fill(String(sample.rows));
          await activate(page.getByRole("button", { name: "Set grid size and clear paint", exact: true }));
        }
        for (const [x, y, color] of sample.cells) await page.locator(`#cell${x}_${y}`).selectOption(String(color));
      } else if (sample.kind === "plot") {
        for (const [x, y] of sample.points) {
          await page.locator("#new_x").fill(String(x));
          await page.locator("#new_y").fill(String(y));
          await activate(page.getByRole("button", { name: "Add point", exact: true }));
        }
      } else if (["number_line", "dot_plot", "box_plot"].includes(sample.kind)) {
        if (sample.partition) {
          await page.locator("#parts").fill(String(sample.denominator));
          await activate(page.getByRole("button", { name: "Set intervals and clear markers", exact: true }));
        }
        if (sample.kind === "box_plot") {
          for (let i = 0; i < 5; i++) await page.locator(`#position${i}`).fill(sample.positions[i]);
        } else {
          for (const p of sample.positions) {
            await page.locator("#new_position").fill(p);
            await activate(page.getByRole("button", { name: "Add marker", exact: true }));
          }
        }
      } else if (sample.kind === "bars") {
        for (let i = 0; i < sample.heights.length; i++) await page.locator(`#height${i}`).fill(String(sample.heights[i]));
      } else if (sample.kind === "sequence") {
        await page.locator("#sequence").fill(sample.sequence.join(", "));
      }
      await activate(page.getByRole("button", { name: "Check my response", exact: true }));
      assert.equal(await page.locator("#feedback").count(), 1, `${sample.kind}: ${await page.locator("main").textContent()}`);
      assert.match(await page.locator("#feedback").textContent(), /Correct\./, sample.kind);
      await page.setViewportSize({ width: 320, height: 900 });
      await noOverflow(sample.kind);
      await page.setViewportSize({ width: 1280, height: 900 });
    }
    // Pointer-free story selection, answer-group operation and no-JavaScript grading.
    await page.goto(config.base + "/");
    await activate(page.getByRole("button", { name: "Start Kindergarten story", exact: true }));
    await audit("story");
    const choices = page.getByRole("radio");
    await choices.first().focus();
    await page.keyboard.press("ArrowRight");
    assert(await choices.nth(1).isChecked());
    await activate(page.getByRole("button", { name: "Check answer", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\.|Not yet\./);
    await page.goto(config.base + "/parent");
    const summary = page.locator("details summary").first();
    await summary.focus();
    await summary.press("Space");
    assert.equal(await summary.evaluate(el => el.parentElement.open), true);
    await summary.press("Escape");
    assert.equal(await summary.evaluate(el => el.parentElement.open), false);
    assert.equal(await summary.evaluate(el => document.activeElement === el), true);
    const noJS = await browser.newContext({ javaScriptEnabled: false });
    await noJS.addCookies([{ name: "tony_session", value: config.key, url: config.base }]);
    const plain = await noJS.newPage();
    const entry = config.cases.find(c => c.kind === "entry");
    await plain.goto(config.base + entry.url);
    for (let i = 0; i < entry.entries.length; i++) await plain.locator(`#entry${i}`).fill(entry.entries[i]);
    await Promise.all([plain.waitForNavigation(), plain.getByRole("button", { name: "Check my response", exact: true }).press("Enter")]);
    assert.match(await plain.locator("#feedback").textContent(), /Correct\./);
    await noJS.close();
    assert.deepEqual(errors, [], "browser JavaScript errors");
    assert.deepEqual(external, [], "runtime external requests");
    console.log("PASS: axe scans, keyboard story and all 10 task modes, no-JS grading, 200% text, 320px reflow, focus, local-only opt-in speech, no external requests.");
  } catch (error) {
    console.error("Browser diagnostics:", diagnostics(), stderr.slice(-4000));
    throw error;
  } finally {
    if (browser) await browser.close();
    server.stdin.end("stop\n");
    if (server.exitCode === null) await once(server, "exit");
    if (stderr && server.exitCode) process.stderr.write(stderr);
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
