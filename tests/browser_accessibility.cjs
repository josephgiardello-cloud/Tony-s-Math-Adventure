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
  let setupServer;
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
    await audit("learner sign in");
    await page.getByLabel("Learner PIN").fill("123456");
    await activate(page.getByRole("button", { name: "Open learner", exact: true }));
    const activeContext = await page.locator("body").getAttribute("data-profile-context");
    for (const sample of config.cases) {
      const url = new URL(sample.url, config.base);
      url.searchParams.set("profile_context", activeContext);
      sample.url = url.pathname + url.search;
    }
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
    const noOverflow = async label => {
      const overflow = await page.evaluate(() => ({
        width: document.documentElement.scrollWidth,
        viewport: innerWidth,
        elements: [...document.querySelectorAll("*")].filter(el => el.getBoundingClientRect().right > innerWidth + 1)
          .slice(0, 8).map(el => `${el.tagName}.${el.className.baseVal ?? el.className}`),
      }));
      assert(overflow.width <= overflow.viewport + 1, `horizontal page overflow: ${label} ${JSON.stringify(overflow)}`);
    };
    for (const route of ["/", "/academy", "/expeditions", "/parent", "/settings", "/help"]) {
      await page.goto(config.base + route);
      await noOverflow(route);
    }
    const groupsUrl = new URL("/lesson?id=K.CC.C.6&stage=independent&authored=0", config.base);
    groupsUrl.searchParams.set("profile_context", activeContext);
    await page.goto(groupsUrl.href);
    await audit("group comparison at 200 percent high contrast");
    await noOverflow("group comparison");
    const rows = page.locator('[aria-label="Scrollable groups of dots"] tbody tr');
    assert.equal(await rows.count(), 4);
    assert.match(await rows.nth(1).textContent(), /Group A, row 2/);
    assert.match(await rows.nth(3).textContent(), /Group B, row 2/);
    const counts = await Promise.all([0, 1, 2, 3].map(i => rows.nth(i).locator(".sr-only").filter({ hasText: /^object$/ }).count()));
    const a = counts[0] + counts[1], b = counts[2] + counts[3];
    await page.locator("#entry0").fill(a > b ? "more" : a < b ? "fewer" : "equal");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const solutionUrl = new URL("/lesson?id=5.NF.A.1&stage=independent&authored=0", config.base);
    solutionUrl.searchParams.set("profile_context", activeContext);
    await page.goto(solutionUrl.href);
    assert.equal(await page.getByRole("heading", { name: "Verified solution steps", exact: true }).count(), 0);
    await activate(page.getByRole("button", { name: "Show solution steps (reveals answer; counts as help)", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /counts as help/);
    assert.equal(await page.locator(":focus").getAttribute("id"), "feedback");
    const solution = page.getByRole("region", { name: "Verified solution steps", exact: true });
    assert.equal(await solution.locator("ol > li").count(), 4);
    await audit("explicit verified solution steps at 200 percent");
    await noOverflow("verified solution steps");
    await activate(page.getByRole("button", { name: "Reset this same problem", exact: true }));
    assert.equal(await page.getByRole("heading", { name: "Verified solution steps", exact: true }).count(), 0);
    assert.match(await page.locator("main").textContent(), /Help has already been used/);
    const fractionAreaUrl = new URL("/lesson?id=5.NF.B.4b&stage=independent&authored=0", config.base);
    fractionAreaUrl.searchParams.set("profile_context", activeContext);
    await page.goto(fractionAreaUrl.href);
    await audit("fraction area construction at 200 percent");
    await noOverflow("fraction area construction");
    const factorLabels = await page.locator(".question math").evaluateAll(nodes => nodes.map(node => node.getAttribute("aria-label")));
    assert.equal(factorLabels.length, 2);
    const [widthFactor, heightFactor] = factorLabels.map(label => {
      const match = label.match(/^(\d+) over (\d+)$/);
      assert(match);
      return match.slice(1).map(Number);
    });
    for (let y = 0; y < heightFactor[1]; y++)
      for (let x = 0; x < widthFactor[1]; x++) {
        const color = x < widthFactor[0] && y < heightFactor[0] ? 3 :
          x < widthFactor[0] ? 1 : y < heightFactor[0] ? 2 : 0;
        if (color) await page.getByLabel(`Row ${y + 1}, column ${x + 1}`).selectOption(String(color));
      }
    await activate(page.getByRole("button", { name: "Update construction without grading", exact: true }));
    assert.equal(await page.locator("svg.graph rect.pattern3").count(), widthFactor[0] * heightFactor[0]);
    const areaExtents = await page.locator("svg.graph rect.sector").evaluateAll(rects => [
      Math.max(...rects.map(rect => Number(rect.getAttribute("x")) + Number(rect.getAttribute("width")))) -
        Math.min(...rects.map(rect => Number(rect.getAttribute("x")))),
      Math.max(...rects.map(rect => Number(rect.getAttribute("y")) + Number(rect.getAttribute("height")))) -
        Math.min(...rects.map(rect => Number(rect.getAttribute("y")))),
    ]);
    assert(Math.abs(areaExtents[0] - areaExtents[1]) < 0.000001, "area whole must be square");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const noJsAreaContext = await browser.newContext({ javaScriptEnabled: false, storageState: await context.storageState() });
    const noJsAreaPage = await noJsAreaContext.newPage();
    await noJsAreaPage.goto(fractionAreaUrl.href);
    await Promise.all([
      noJsAreaPage.waitForNavigation(),
      noJsAreaPage.getByRole("button", { name: "New problem", exact: true }).click(),
    ]);
    const noJsAreaFactors = (await noJsAreaPage.locator(".question math").evaluateAll(nodes =>
      nodes.map(node => node.getAttribute("aria-label")))).map(label => {
      const match = label.match(/^(\d+) over (\d+)$/);
      assert(match);
      return match.slice(1).map(Number);
    });
    assert.equal(noJsAreaFactors.length, 2);
    for (let y = 0; y < noJsAreaFactors[1][1]; y++)
      for (let x = 0; x < noJsAreaFactors[0][1]; x++) {
        const color = x < noJsAreaFactors[0][0] && y < noJsAreaFactors[1][0] ? 3 :
          x < noJsAreaFactors[0][0] ? 1 : y < noJsAreaFactors[1][0] ? 2 : 0;
        if (color) await noJsAreaPage.getByLabel(`Row ${y + 1}, column ${x + 1}`).selectOption(String(color));
      }
    await Promise.all([
      noJsAreaPage.waitForNavigation(),
      noJsAreaPage.getByRole("button", { name: "Check my response", exact: true }).click(),
    ]);
    assert.match(await noJsAreaPage.locator("#feedback").textContent(), /Correct\./);
    await noJsAreaContext.close();
    const equalSharesUrl = new URL("/lesson?id=2.G.A.3&stage=teaching", config.base);
    equalSharesUrl.searchParams.set("profile_context", activeContext);
    await page.goto(equalSharesUrl.href);
    await audit("equal-shares explanation at 200 percent");
    await noOverflow("equal-shares explanation");
    assert.match(await page.locator("#activity").textContent(), /different shapes.*same amount/i);
    const parityUrl = new URL("/lesson?id=2.OA.C.3&stage=retention&authored=0", config.base);
    parityUrl.searchParams.set("profile_context", activeContext);
    await page.goto(parityUrl.href);
    await audit("fresh parity construction at 200 percent");
    await noOverflow("fresh parity construction");
    const parityCount = (await page.locator("#activity").textContent()).match(/Paint (\d+) BLUE counters/);
    assert.ok(parityCount);
    const parityCells = page.locator('select[id^="cell"]');
    for (let i = 0; i < Number(parityCount[1]); i++) await parityCells.nth(i).selectOption("1");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    for (const lesson of ["3.NF.A.3b", "4.NF.A.1"]) {
      const stripUrl = new URL(`/lesson?id=${lesson}&stage=independent&authored=0`, config.base);
      stripUrl.searchParams.set("profile_context", activeContext);
      await page.goto(stripUrl.href);
      await audit(`${lesson} paired strips at 200 percent`);
      await noOverflow(`${lesson} paired strips`);
      const fraction = (await page.locator(".question math").getAttribute("aria-label")).match(/^(\d+) over (\d+)$/);
      assert(fraction);
      const numerator = Number(fraction[1]), denominator = Number(fraction[2]);
      const labels = await page.locator('[aria-label="Fraction strip construction"] th').allTextContents();
      const parts = labels.map(label => Number(label.match(/(\d+) equal parts/)[1]));
      assert.equal(parts[0], denominator);
      for (let row = 0; row < 2; row++) {
        const filled = numerator * parts[row] / denominator;
        assert(Number.isInteger(filled));
        for (let part = 1; part <= filled; part++)
          await page.getByLabel(`Strip ${"AB"[row]}, part ${part} of ${parts[row]}`).selectOption("1");
      }
      await activate(page.getByRole("button", { name: "Update construction without grading", exact: true }));
      const preview = page.locator("svg.graph rect.sector");
      assert.equal(await preview.count(), parts[0] + parts[1]);
      assert.equal(await page.locator("svg.graph rect.pattern1").count(), numerator + numerator * parts[1] / denominator);
      const extent = await preview.evaluateAll((rects, counts) => counts.map((count, row) => {
        const start = row ? counts[0] : 0;
        const first = rects[start], last = rects[start + count - 1];
        return [Number(first.getAttribute("x")), Number(last.getAttribute("x")) + Number(last.getAttribute("width"))];
      }), parts);
      assert.deepEqual(extent, [[30, 630], [30, 630]], "both strips depict the same-sized whole");
      await activate(page.getByRole("button", { name: "Check my response", exact: true }));
      assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    }
    const noJsStripContext = await browser.newContext({ javaScriptEnabled: false, storageState: await context.storageState() });
    const noJsStripPage = await noJsStripContext.newPage();
    const noJsStripUrl = new URL("/lesson?id=4.NF.A.1&stage=independent&authored=0", config.base);
    noJsStripUrl.searchParams.set("profile_context", activeContext);
    await noJsStripPage.goto(noJsStripUrl.href);
    await Promise.all([
      noJsStripPage.waitForNavigation(),
      noJsStripPage.getByRole("button", { name: "New problem", exact: true }).click(),
    ]);
    const noJsFraction = (await noJsStripPage.locator(".question math").getAttribute("aria-label")).match(/^(\d+) over (\d+)$/);
    assert(noJsFraction);
    const [noJsNumerator, noJsDenominator] = noJsFraction.slice(1).map(Number);
    const noJsParts = (await noJsStripPage.locator('[aria-label="Fraction strip construction"] th').allTextContents())
      .map(label => Number(label.match(/(\d+) equal parts/)[1]));
    for (let row = 0; row < 2; row++)
      for (let part = 1; part <= noJsNumerator * noJsParts[row] / noJsDenominator; part++)
        await noJsStripPage.getByLabel(`Strip ${"AB"[row]}, part ${part} of ${noJsParts[row]}`).selectOption("1");
    await Promise.all([
      noJsStripPage.waitForNavigation(),
      noJsStripPage.getByRole("button", { name: "Check my response", exact: true }).click(),
    ]);
    assert.match(await noJsStripPage.locator("body").innerText(), /Correct\./);
    await noJsStripContext.close();
    const wholeFractionUrl = new URL("/lesson?id=3.NF.A.3c&stage=application&authored=0", config.base);
    wholeFractionUrl.searchParams.set("profile_context", activeContext);
    await page.goto(wholeFractionUrl.href);
    await audit("whole-fraction number line at 200 percent");
    await noOverflow("whole-fraction number line");
    const fractionalLength = await page.locator(".question math").getAttribute("aria-label");
    const parts = fractionalLength.match(/^(\d+) over (\d+)$/);
    assert(parts, "the trail length must have an accessible fraction");
    const wholeLength = Number(parts[1]) / Number(parts[2]);
    assert(Number.isInteger(wholeLength));
    await page.getByLabel("New marker position", { exact: true }).fill(String(wholeLength));
    await activate(page.getByRole("button", { name: "Add marker", exact: true }));
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const numeralsUrl = new URL("/lesson?id=K.CC.C.7&stage=independent&authored=0", config.base);
    numeralsUrl.searchParams.set("profile_context", activeContext);
    await page.goto(numeralsUrl.href);
    await audit("numeral comparison at 200 percent high contrast");
    await noOverflow("numeral comparison");
    const pair = (await page.locator('label[for="entry0"]').textContent()).match(/(\d+) __ (\d+)/);
    const left = Number(pair[1]), right = Number(pair[2]);
    await page.locator("#entry0").fill(left < right ? "<" : left > right ? ">" : "=");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    numeralsUrl.searchParams.set("stage", "application");
    await page.goto(numeralsUrl.href);
    await audit("numeral comparison application");
    await noOverflow("numeral comparison application");
    const markers = (await page.locator("#activity").textContent()).match(/markers (\d+) and (\d+)/);
    const first = Number(markers[1]), second = Number(markers[2]);
    await page.locator("#entry0").fill(first === second ? "equal" : String(Math.max(first, second)));
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    numeralsUrl.searchParams.set("stage", "retention");
    await page.goto(numeralsUrl.href);
    await audit("numeral comparison selection");
    await noOverflow("numeral comparison selection");
    const choiceText = await page.locator('input[name="selected"]').first().locator("..").textContent();
    const values = choiceText.match(/(\d+).*?(\d+)/);
    const firstChoice = Number(values[1]), secondChoice = Number(values[2]);
    const answerIndex = firstChoice < secondChoice ? 0 : firstChoice === secondChoice ? 1 : 2;
    await page.locator('input[name="selected"]').nth(answerIndex).focus();
    await page.keyboard.press("Space");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const kindergartenStoryUrl = new URL("/lesson?id=K.OA.A.2&stage=application&authored=0", config.base);
    kindergartenStoryUrl.searchParams.set("profile_context", activeContext);
    await page.goto(kindergartenStoryUrl.href);
    await audit("kindergarten story at 200 percent high contrast");
    await noOverflow("kindergarten story");
    const placeCompareUrl = new URL("/lesson?id=2.NBT.A.4&stage=application&authored=0", config.base);
    placeCompareUrl.searchParams.set("profile_context", activeContext);
    await page.goto(placeCompareUrl.href);
    await audit("three-digit comparison at 200 percent high contrast");
    await noOverflow("three-digit comparison");
    const amounts = (await page.locator("#activity").textContent()).match(
      /Tony has (\d+) hundreds, (\d+) tens and (\d+) ones\. Mia has (\d+) hundreds, (\d+) tens and (\d+) ones/);
    assert(amounts, "the application must describe both amounts");
    const tony = 100 * Number(amounts[1]) + 10 * Number(amounts[2]) + Number(amounts[3]);
    const mia = 100 * Number(amounts[4]) + 10 * Number(amounts[5]) + Number(amounts[6]);
    const placeAnswer = tony > mia ? "Tony has more" : tony < mia ? "Mia has more" : "They have equal amounts";
    await page.getByLabel(placeAnswer, { exact: true }).focus();
    await page.keyboard.press("Space");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    placeCompareUrl.searchParams.set("stage", "retention");
    await page.goto(placeCompareUrl.href);
    await audit("three-digit comparison place selection");
    await noOverflow("three-digit comparison place selection");
    const oneMoreUrl = new URL("/lesson?id=K.CC.B.4c&stage=independent&authored=0", config.base);
    oneMoreUrl.searchParams.set("profile_context", activeContext);
    await page.goto(oneMoreUrl.href);
    await audit("one more at 200 percent high contrast");
    await noOverflow("one more");
    const oneMoreRows = page.locator('[aria-label="Scrollable groups of dots"] tbody tr');
    assert.equal(await oneMoreRows.count(), 4);
    assert.equal(await oneMoreRows.nth(0).locator("td").count(), 8);
    const totalDots = await oneMoreRows.locator(".sr-only").filter({ hasText: /^object$/ }).count();
    await page.locator("#entry0").fill(String(totalDots));
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    oneMoreUrl.searchParams.set("stage", "application");
    await page.goto(oneMoreUrl.href);
    await audit("one more construction at 200 percent high contrast");
    await noOverflow("one more construction");
    const starting = Number((await page.locator("#activity").textContent()).match(/Show (\d+) starting counters/)[1]);
    const oneMoreCells = page.locator('[aria-label="Tile construction"] select');
    for (let i = 0; i < starting; i++) await oneMoreCells.nth(i).selectOption("1");
    await oneMoreCells.nth(starting).selectOption("2");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const countUrl = new URL("/lesson?id=K.CC.B.5&stage=independent&authored=0", config.base);
    countUrl.searchParams.set("profile_context", activeContext);
    await page.goto(countUrl.href);
    await audit("fresh counting at 200 percent high contrast");
    await noOverflow("fresh counting");
    const dotCount = await page.locator(".collection .sr-only").filter({ hasText: /^object$/ }).count();
    assert(dotCount >= 1 && dotCount <= 20);
    await page.locator("#entry0").fill(String(dotCount));
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    countUrl.searchParams.set("stage", "application");
    await page.goto(countUrl.href);
    await audit("fresh counting construction at 200 percent high contrast");
    await noOverflow("fresh counting construction");
    const prompt = await page.locator("#activity").textContent();
    const needed = Number(prompt.match(/Help Tony prepare (\d+) counters/)[1]);
    assert(needed >= 1 && needed <= 20 && needed !== dotCount);
    const cells = page.locator('[aria-label="Tile construction"] select');
    for (let i = 0; i < needed; i++) await cells.nth(i).selectOption("1");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const clockUrl = new URL(config.clock_url, config.base);
    clockUrl.searchParams.set("profile_context", activeContext);
    await page.goto(clockUrl.href);
    await audit("clock at 200 percent high contrast");
    await noOverflow("clock");
    assert.equal(await page.getByRole("img", { name: /short hand points halfway between 8 and 9; long hand points to 6/ }).count(), 1);
    await page.locator("#entry0").fill("9");
    await page.locator("#entry1").fill("30");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /hour the short hand has already passed/);
    await page.locator("#entry0").fill("8");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const arrayUrl = new URL(config.array_url, config.base);
    arrayUrl.searchParams.set("profile_context", activeContext);
    await page.goto(arrayUrl.href);
    await audit("array at 200 percent high contrast");
    await noOverflow("array");
    assert.equal(await page.locator("table.collection tr").count(), 3);
    assert.equal(await page.locator("table.collection td").count(), 6);
    await page.locator("#entry0").fill("6");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Not yet/);
    await page.locator("#entry0").fill("2+2+2=6");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    await page.evaluate(() => {
      const body = document.querySelector("table.collection tbody");
      for (const row of body.rows) {
        while (row.cells.length < 5) row.append(row.cells[0].cloneNode(true));
      }
      while (body.rows.length < 5) body.append(body.rows[0].cloneNode(true));
    });
    await noOverflow("five-column array");
    const arrayRegion = page.getByRole("region", { name: "Scrollable array" });
    assert(await arrayRegion.evaluate(el => el.scrollWidth > el.clientWidth));
    await arrayRegion.focus();
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(() => document.querySelector('[aria-label="Scrollable array"]').scrollLeft > 0);
    const rulerUrl = new URL(config.ruler_url, config.base);
    rulerUrl.searchParams.set("profile_context", activeContext);
    await page.goto(rulerUrl.href);
    await audit("ruler at 200 percent high contrast");
    await noOverflow("ruler");
    assert.equal(await page.getByRole("img", { name: /Strip A starts at 0 and ends at 7.*Strip B starts at 0 and ends at 4/ }).count(), 1);
    const rulerRegion = page.getByRole("region", { name: "Scrollable ruler" });
    assert(await rulerRegion.evaluate(el => el.scrollWidth > el.clientWidth));
    assert.equal(await rulerRegion.locator("svg text").first().evaluate(el => getComputedStyle(el).fontSize), "32px");
    await rulerRegion.focus();
    await page.keyboard.press("ArrowRight");
    await page.waitForFunction(() => document.querySelector('[aria-label="Scrollable ruler"]').scrollLeft > 0);
    await page.locator("#entry0").fill("7");
    await page.locator("#entry1").fill("4");
    await page.locator("#entry2").fill("4");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /spaces between the end marks/);
    await page.locator("#entry2").fill("3");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    const moneyUrl = new URL(config.money_url, config.base);
    moneyUrl.searchParams.set("profile_context", activeContext);
    await page.goto(moneyUrl.href);
    await audit("money at 200 percent high contrast");
    await noOverflow("money");
    assert.match(await page.locator("body").textContent(), /two digits after the decimal point/);
    await page.locator("#entry0").fill("0.50");
    await page.locator("#entry1").fill("1.50");
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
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
      if (sample.event_grid) {
        assert.equal(await page.locator('select[id^="cell"]').count(), sample.columns * sample.rows);
        assert.equal(await page.locator('select[id^="cell"]').first().getByRole("option", { name: "In event", exact: true }).count(), 1);
      }
      if (sample.reference) {
        assert.match(await page.locator("#activity").textContent(), /Given figure.*A =.*B =.*C =/);
        assert.equal(await page.locator('svg polyline[stroke-dasharray]').count(), 1);
      }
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
        if (sample.solution_ray) {
          await page.getByLabel("Ray direction", { exact: true }).selectOption(sample.entries[0]);
          await page.getByLabel("Endpoint type", { exact: true }).selectOption(sample.entries[1]);
          await activate(page.getByRole("button", { name: "Update construction without grading", exact: true }));
          assert.equal(await page.locator("svg .solution-ray").count(), 1);
          assert.equal(await page.locator(`svg .ray-endpoint.${sample.entries[1]}`).count(), 1);
          assert.match(await page.locator("#activity").textContent(), /beyond the displayed window/);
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
    const rayContext = await browser.newContext({ javaScriptEnabled: false, storageState: await context.storageState() });
    const rayPage = await rayContext.newPage();
    const rayUrl = new URL(config.no_js_ray.url, config.base);
    rayUrl.searchParams.set("profile_context", activeContext);
    await rayPage.goto(rayUrl.href);
    await rayPage.getByLabel("Ray direction", { exact: true }).selectOption(config.no_js_ray.entries[0]);
    await rayPage.getByLabel("Endpoint type", { exact: true }).selectOption(config.no_js_ray.entries[1]);
    await rayPage.locator("#new_position").fill(config.no_js_ray.positions[0]);
    await Promise.all([
      rayPage.waitForNavigation(),
      rayPage.getByRole("button", { name: "Add marker", exact: true }).click(),
    ]);
    assert.equal(await rayPage.locator("svg .solution-ray").count(), 1);
    await Promise.all([
      rayPage.waitForNavigation(),
      rayPage.getByRole("button", { name: "Check my response", exact: true }).click(),
    ]);
    assert.match(await rayPage.locator("#feedback").textContent(), /Correct\./);
    await rayContext.close();
    const fractionLocation = new URL("/lesson?id=3.NF.A.2b&stage=independent", config.base);
    fractionLocation.searchParams.set("profile_context", activeContext);
    await page.goto(fractionLocation.href);
    await audit("fresh fraction location");
    const fractionLabel = await page.locator("#activity math").first().getAttribute("aria-label");
    const fractionMatch = fractionLabel.match(/^(\d+) over (\d+)$/);
    assert(fractionMatch, `fresh fraction label: ${fractionLabel}`);
    const [fractionNumerator, fractionDenominator] = fractionMatch.slice(1).map(Number);
    const equivalentParts = [2, 3, 4, 6, 8].filter(parts => fractionNumerator * parts % fractionDenominator === 0);
    await page.locator("#parts").fill(String(equivalentParts[equivalentParts.length - 1]));
    await activate(page.getByRole("button", { name: "Set intervals and clear markers", exact: true }));
    await page.locator("#new_position").fill(`${fractionMatch[1]}/${fractionMatch[2]}`);
    await activate(page.getByRole("button", { name: "Add marker", exact: true }));
    await activate(page.getByRole("button", { name: "Check my response", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Correct\./);
    await page.setViewportSize({ width: 320, height: 900 });
    await noOverflow("fresh fraction location");
    await page.setViewportSize({ width: 1280, height: 900 });
    const noJsLineContext = await browser.newContext({ javaScriptEnabled: false, storageState: await context.storageState() });
    const noJsLinePage = await noJsLineContext.newPage();
    await noJsLinePage.goto(fractionLocation.href);
    await Promise.all([
      noJsLinePage.waitForNavigation(),
      noJsLinePage.getByRole("button", { name: "New problem", exact: true }).click(),
    ]);
    const noJsLineFraction = (await noJsLinePage.locator(".question math").first().getAttribute("aria-label"))
      .match(/^(\d+) over (\d+)$/);
    assert(noJsLineFraction);
    await noJsLinePage.locator("#parts").fill(noJsLineFraction[2]);
    await Promise.all([
      noJsLinePage.waitForNavigation(),
      noJsLinePage.getByRole("button", { name: "Set intervals and clear markers", exact: true }).click(),
    ]);
    await noJsLinePage.locator("#new_position").fill(`${noJsLineFraction[1]}/${noJsLineFraction[2]}`);
    await Promise.all([
      noJsLinePage.waitForNavigation(),
      noJsLinePage.getByRole("button", { name: "Add marker", exact: true }).click(),
    ]);
    await Promise.all([
      noJsLinePage.waitForNavigation(),
      noJsLinePage.getByRole("button", { name: "Check my response", exact: true }).click(),
    ]);
    assert.match(await noJsLinePage.locator("#feedback").textContent(), /Correct\./);
    await noJsLineContext.close();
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
    await page.goto(config.base + "/");
    await page.setViewportSize({ width: 320, height: 900 });
    await audit("station load selection");
    await noOverflow("station load selection");
    await page.setViewportSize({ width: 1280, height: 900 });
    const stationLoad = page.getByLabel("Starting load for library first", { exact: true });
    await stationLoad.focus();
    await page.keyboard.press("End");
    assert.equal(await stationLoad.inputValue(), "12");
    await activate(page.getByRole("button", { name: "Station Delivery: library first", exact: true }));
    await audit("station delivery");
    assert.match(await page.locator("#activity").textContent(), /library first/);
    for (const [index, answer] of ["40", "22", "35", "16", "14", "0"].entries()) {
      await page.getByRole("radio", { name: answer, exact: true }).focus();
      await page.keyboard.press("Space");
      await activate(page.getByRole("button", { name: "Check answer", exact: true }));
      assert.match(await page.locator("#feedback").textContent(), /Correct\./);
      if (index === 0) {
        await page.goto(config.base + "/");
        await audit("station resume controls");
        assert(await page.getByRole("button", { name: "Restart Station Delivery: library first", exact: true }).isVisible());
        await activate(page.getByRole("button", { name: "Resume Station Delivery: library first", exact: true }));
        assert.match(await page.locator("#activity").textContent(), /40 packages/);
      }
      if (index < 5) await activate(page.getByRole("button", { name: "Continue story", exact: true }));
    }
    assert.match(await page.locator("#activity").textContent(), /empty train rolls back/);
    await page.setViewportSize({ width: 320, height: 900 });
    await noOverflow("station delivery");
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(config.base + "/parent");
    const summary = page.locator("details summary").first();
    await summary.focus();
    await summary.press("Space");
    assert.equal(await summary.evaluate(el => el.parentElement.open), true);
    await summary.press("Escape");
    assert.equal(await summary.evaluate(el => el.parentElement.open), false);
    assert.equal(await summary.evaluate(el => document.activeElement === el), true);
    const noJS = await browser.newContext({ javaScriptEnabled: false });
    await noJS.addCookies(await context.cookies(config.base));
    const plain = await noJS.newPage();
    const entry = config.cases.find(c => c.kind === "entry");
    await plain.goto(config.base + entry.url);
    for (let i = 0; i < entry.entries.length; i++) await plain.locator(`#entry${i}`).fill(entry.entries[i]);
    await Promise.all([plain.waitForNavigation(), plain.getByRole("button", { name: "Check my response", exact: true }).press("Enter")]);
    assert.match(await plain.locator("#feedback").textContent(), /Correct\./);
    await noJS.close();
    await page.goto(config.base + "/profiles");
    await audit("teacher sign in");
    await page.getByLabel("Teacher password", { exact: true }).fill("fixture teacher password");
    await activate(page.getByRole("button", { name: "Sign in as teacher", exact: true }));
    await audit("local learners and classroom overview");
    await page.setViewportSize({ width: 320, height: 900 });
    await noOverflow("local classroom overview");
    await page.setViewportSize({ width: 1280, height: 900 });
    const stale = await context.newPage();
    await stale.goto(config.base + "/academy");
    const oldLesson = await stale.locator('a[href^="/lesson?"]').first().getAttribute("href");
    await stale.goto(config.base + "/");
    await page.locator("#name").fill("Learner A");
    await page.getByLabel("New learner PIN (six digits)").fill("654321");
    await activate(page.getByRole("button", { name: "Create learner", exact: true }));
    assert.match(await page.locator("#feedback").textContent(), /Learner created/);
    await activate(page.getByRole("button", { name: "Sign out teacher", exact: true }));
    await page.goto(config.base + "/access");
    await page.getByLabel("Learner", { exact: true }).selectOption({ label: "Learner A" });
    await page.getByLabel("Learner PIN").fill("654321");
    await activate(page.getByRole("button", { name: "Open learner", exact: true }));
    assert.match(await page.locator("header").textContent(), /Current learner: Learner A/);
    await audit("new learner world");
    await Promise.all([stale.waitForNavigation(), stale.getByRole("button", { name: "Start Kindergarten story", exact: true }).press("Enter")]);
    assert.match(await stale.locator('[role="alert"]').textContent(), /learner changed/);
    assert.equal((await stale.goto(config.base + oldLesson)).status(), 400);
    await stale.close();
    await page.goto(config.base + "/access");
    await page.getByLabel("Learner", { exact: true }).selectOption({ label: "Default learner" });
    await page.getByLabel("Learner PIN").fill("123456");
    await activate(page.getByRole("button", { name: "Open learner", exact: true }));
    assert.match(await page.locator("header").textContent(), /Current learner: Default learner/);
    setupServer = spawn(process.platform === "win32" ? "py" : "python3",
      ["-u", path.join("tests", "browser_fixture.py"), "--unconfigured"],
      { cwd: path.join(__dirname, ".."), stdio: ["pipe", "pipe", "pipe"] });
    const setupConfig = await new Promise((resolve, reject) => {
      let output = "";
      let setupStderr = "";
      const timeout = setTimeout(() => reject(new Error("Setup fixture timed out: " + setupStderr)), 30000);
      setupServer.stderr.on("data", data => { setupStderr += data; });
      setupServer.once("exit", code => { clearTimeout(timeout); reject(new Error(`Setup fixture exited ${code}: ${setupStderr}`)); });
      setupServer.stdout.on("data", data => {
        output += data;
        const line = output.split(/\r?\n/).find(text => text.startsWith('{"base"'));
        if (line) { clearTimeout(timeout); resolve(JSON.parse(line)); }
      });
    });
    const setupCheckContext = await browser.newContext({ viewport: { width: 320, height: 900 } });
    const setupCheck = await setupCheckContext.newPage();
    await setupCheck.goto(`${setupConfig.base}/?key=${setupConfig.key}`);
    const setupAudit = await new AxeBuilder({ page: setupCheck }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    assert.deepEqual(setupAudit.violations.map(v => v.id), [], "axe: first-run setup");
    assert(await setupCheck.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), "setup reflow");
    await setupCheckContext.close();
    const setupContext = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 320, height: 900 } });
    const setupPage = await setupContext.newPage();
    await setupPage.goto(`${setupConfig.base}/?key=${setupConfig.key}`);
    await setupPage.getByLabel("Admin password (7 to 128 characters)").fill("abc1234");
    await setupPage.getByLabel("Confirm admin password").fill("abc1234");
    await setupPage.getByLabel("Default learner PIN (six digits)").fill("123456");
    await Promise.all([setupPage.waitForNavigation(), setupPage.getByRole("button", { name: "Set up access" }).press("Enter")]);
    assert.match(await setupPage.locator("main").textContent(), /Recovery code:/);
    await setupPage.getByRole("link", { name: "Choose a learner" }).click();
    await setupPage.getByLabel("Learner PIN").fill("123456");
    await Promise.all([setupPage.waitForNavigation(), setupPage.getByRole("button", { name: "Open learner" }).press("Enter")]);
    assert.match(await setupPage.locator("header").textContent(), /Current learner: Default learner/);
    await setupContext.close();
    assert.deepEqual(errors, [], "browser JavaScript errors");
    assert.deepEqual(external, [], "runtime external requests");
    console.log("PASS: axe scans, keyboard story and all 10 task modes, no-JS grading, 200% text, 320px reflow, focus, local-only opt-in speech, no external requests.");
  } catch (error) {
    console.error("Browser diagnostics:", diagnostics(), stderr.slice(-4000));
    throw error;
  } finally {
    if (browser) await browser.close();
    if (setupServer) {
      setupServer.stdin.end("stop\n");
      if (setupServer.exitCode === null) await once(setupServer, "exit");
    }
    server.stdin.end("stop\n");
    if (server.exitCode === null) await once(server, "exit");
    if (stderr && server.exitCode) process.stderr.write(stderr);
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
