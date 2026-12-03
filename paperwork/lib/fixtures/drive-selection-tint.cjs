#!/usr/bin/env node
// Build each example page of system and flow, drive it in a headless Chromium at 1400 by 900, and print `PASS <page>` or
// `FAIL <page>: <reasons>` per page, then PASS or FAIL.
// For a node, an edge's label and, on a plan, a task, each hovered and each clicked; for the record a card's chip names, and for a task
// and an area given the class a chip gives; for the node a
// level move leaves; and, on a page with scenarios, for each step of its first scenario, which must mark some record step, some past
// and some next:
//   frame   no record the reader's attention marks changes its border colour, style or width, outline, box shadow, transform, line
//           width or dash from its resting value, nor any element drawn inside one; a record the page dims steps back and is not
//           marked, so it is left out.
//   tint    the marked box's fill differs from its resting fill, and its text reads at 4.5:1 or more against it.
//   motion  while the mark arrives and once it has settled, no animation runs on a marked record and every transition on one moves
//           only a colour or opacity;
//           the scenario's travelling dot is play, not a mark, so it is left out.
//   move    while a level move runs, nothing on the page draws an outline or a ring.
//
// usage: drive-selection-tint.cjs
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");
const { missing, launch } = require(path.join(__dirname, "..", "launch-browser.cjs"));

if (process.argv.length > 2) {
  console.error("usage: drive-selection-tint.cjs");
  process.exit(2);
}
const PLUGIN = path.join(__dirname, "..", "..");
const SETTLE = 800; // past the longest state transition, so a value read is the one the state rests at
const COLOURS = (["background-color", "color", "stroke", "fill", "opacity", "border-color", "border-top-color", "border-right-color", "border-bottom-color", "border-left-color"]);
const MARKS = ".on, .pinned, .named, .step, .next, .past";
const named = new Set(); // the skills on one of whose pages a chip named a drawn record, since a page whose cards name none cannot show it

// ---- in the page ----
function snapshot(marks) { // each drawn element's frame, keyed by its record and order, and which of them a state marks
  const keys = {}, out = {};
  for (const element of document.querySelectorAll("#diagram *")) {
    if (element.closest(".stage.old, #token")) continue;
    const owner = element.closest("[data-id], [data-for], [data-edge]"), id = owner ? owner.dataset.id || owner.dataset.for || owner.dataset.edge : "";
    const base = `${element.tagName.toLowerCase()}|${id}|${element.classList[0] || ""}`, n = keys[base] = (keys[base] || 0) + 1;
    const style = getComputedStyle(element);
    out[`${base}|${n}`] = {
      frame: ["borderTopColor", "borderTopStyle", "borderTopWidth", "borderLeftColor", "borderLeftWidth", "outlineStyle", "outlineWidth", "boxShadow", "transform", "translate", "scale", "strokeWidth", "strokeDasharray"].map((key) => `${key}=${style[key]}`),
      fill: style.backgroundColor, text: style.color, marked: !!element.closest(marks), own: element.matches(marks), dim: !!element.closest(".dim") && !element.closest(marks),
    };
  }
  return out;
}
function contrast([fill, text]) { // WCAG 2.2 contrast of TEXT on FILL, each laid over the page's canvas first
  const canvas = document.createElement("canvas"), context = canvas.getContext("2d", { willReadFrequently: true });
  canvas.width = canvas.height = 1;
  const over = (colour) => { context.fillStyle = getComputedStyle(document.body).backgroundColor; context.fillRect(0, 0, 1, 1); context.fillStyle = colour; context.fillRect(0, 0, 1, 1); return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const luminance = (rgb) => rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const [a, b] = [luminance(over(fill)), luminance(over(text))].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}
function running([marks, colours]) { // the animations and transitions running now on a marked record that move more than a colour
  return document.getAnimations().filter((animation) => {
    const target = animation.effect && animation.effect.target;
    if (!target || !target.closest || !target.closest("#diagram") || target.closest("#token, .stage.old")) return false;
    if (!target.closest(marks)) return false;
    return !(animation.transitionProperty && colours.includes(animation.transitionProperty));
  }).map((animation) => `${animation.transitionProperty || animation.animationName || "animation"} on ${animation.effect.target.className.baseVal ?? animation.effect.target.className}`);
}
function ringed() { // what draws an outline or a ring now, the scenario's travelling dot left out as play
  return [...document.querySelectorAll("#origin, #diagram *")].filter((element) => !element.closest("#token")).filter((element) => {
    const style = getComputedStyle(element);
    return (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || / 0px 0px 0px [1-9]/.test(style.boxShadow);
  }).map((element) => element.id || String(element.className.baseVal ?? element.className));
}

// ---- the runner ----
function build(skill, example, folder) {
  const target = path.join(folder, `${skill}-${example}.html`);
  const made = spawnSync("python3", [path.join(PLUGIN, "skills", skill, "scripts", "make-page.py"), path.join(PLUGIN, "skills", skill, "examples", example, "contract.json"), target], { encoding: "utf8" });
  if (made.status !== 0) throw new Error(`make-page.py refused ${skill}/${example}: ${(made.stdout + made.stderr).trim().split("\n").slice(-1)[0]}`);
  return target;
}
async function open(browser, url) {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(url);
  await page.waitForTimeout(1200);
  return page;
}
// Compare one state's snapshot against the resting one, adding a reason per broken fact.
function judge(label, rest, now, reasons, boxed) {
  let marked = 0;
  for (const [key, fact] of Object.entries(now)) {
    if (!fact.marked || fact.dim || !rest[key]) continue;
    marked += 1;
    const moved = fact.frame.filter((value, i) => value !== rest[key].frame[i]);
    if (moved.length) reasons.push(`${label}: ${key.split("|").slice(0, 3).join(" ")} changed ${moved.join(", ")}`);
  }
  if (!marked) reasons.push(`${label}: no record was marked`);
  for (const key of boxed) {
    const fact = now[key], before = rest[key];
    if (!fact || !before) { reasons.push(`${label}: the marked box ${key} is gone`); continue; }
    if (fact.fill === before.fill) reasons.push(`${label}: ${key.split("|").slice(0, 3).join(" ")} keeps its resting fill`);
  }
}

async function drive(browser, skill, example, file, contract) {
  const reasons = [], url = "file://" + file;
  const probe = await open(browser, url), rest = await probe.evaluate(snapshot, MARKS);
  const targets = await probe.evaluate(() => ["#diagram .node[data-id]", "#diagram .label[data-edge], #diagram .edge-label[data-id]", "#diagram .task[data-id]"]
    .map((selector) => document.querySelector(selector)).filter(Boolean).map((element) => ({ id: element.dataset.id || element.dataset.edge, selector: `[data-${element.dataset.id ? "id" : "edge"}="${element.dataset.id || element.dataset.edge}"]`, kind: element.classList[0] })));
  await probe.close();
  // the boxes of record ID that a state marks: its node, label or task
  const boxedKeys = (now, id) => Object.keys(now).filter((key) => now[key].own && !now[key].dim && /^(div|span)\|/.test(key) && key.split("|")[1] === id && /\|(node|label|edge-label|task)\|/.test(key));
  const stillRunning = (label, motion) => { if (motion.length) reasons.push(`${label}: ${[...new Set(motion)].slice(0, 3).join("; ")} still runs once settled`); };
  const check = async (label, page, id) => {
    const motion = await page.evaluate(running, [MARKS, COLOURS]);
    if (motion.length) reasons.push(`${label}: ${[...new Set(motion)].slice(0, 3).join("; ")} runs`);
    await page.waitForTimeout(SETTLE);
    const now = await page.evaluate(snapshot, MARKS), boxed = boxedKeys(now, id);
    stillRunning(label, await page.evaluate(running, [MARKS, COLOURS]));
    if (!boxed.length) reasons.push(`${label}: the record is not marked`);
    judge(label, rest, now, reasons, boxed);
    for (const key of boxed) {
      const ratio = await page.evaluate(contrast, [now[key].fill, now[key].text]);
      if (ratio < 4.5) reasons.push(`${label}: ${key.split("|").slice(0, 3).join(" ")} text reads at ${ratio.toFixed(2)}:1`);
    }
  };
  for (const target of targets) for (const how of ["hover", "click"]) {
    const page = await open(browser, url), element = page.locator(`#diagram ${target.selector}`).first();
    await element[how]();
    if (how === "click") await page.mouse.move(2, 898);
    await page.waitForTimeout(how === "hover" ? 500 : 30); // a hover's card waits for the pointer to rest
    await check(`${how} ${target.kind}`, page, target.id);
    await page.close();
  }
  { // a chip in a kept card names a record in the diagram
    const page = await open(browser, url);
    const chip = await page.evaluate(async () => {
      for (const element of document.querySelectorAll("#diagram .node[data-id], #diagram .label[data-edge], #diagram .edge-label[data-id]")) {
        element.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: 1, clientY: 1 }));
        await new Promise((done) => setTimeout(done, 250));
        const ref = [...document.querySelectorAll("#card .ref[data-ref]")].find((one) => document.querySelector(`#diagram [data-id="${one.dataset.ref}"]`));
        if (ref) return ref.dataset.ref;
      }
      return null;
    });
    if (chip) {
      named.add(skill);
      await page.mouse.move(2, 898);
      await page.locator(`#card .ref[data-ref="${chip}"]`).first().hover();
      await page.waitForTimeout(30);
      const motion = await page.evaluate(running, [".named", COLOURS]);
      if (motion.length) reasons.push(`named: ${[...new Set(motion)].slice(0, 3).join("; ")} runs`);
      await page.waitForTimeout(SETTLE);
      const now = await page.evaluate(snapshot, ".named");
      stillRunning("named", await page.evaluate(running, [".named", COLOURS]));
      judge("named", rest, now, reasons, boxedKeys(now, chip));
    }
    await page.close();
  }
  for (const selector of ["#diagram .task[data-id]", "#diagram div.area[data-id]"]) { // a kind no example chip names, given the named class as a chip gives it
    const page = await open(browser, url), id = await page.evaluate((one) => { const element = document.querySelector(one); if (element) element.classList.add("named"); return element && element.dataset.id; }, selector);
    if (id) {
      const label = `named ${selector.split(".")[1].split("[")[0]}`, motion = await page.evaluate(running, [".named", COLOURS]);
      if (motion.length) reasons.push(`${label}: ${[...new Set(motion)].slice(0, 3).join("; ")} runs`);
      await page.waitForTimeout(SETTLE);
      const now = await page.evaluate(snapshot, ".named");
      stillRunning(label, await page.evaluate(running, [".named", COLOURS]));
      judge(label, rest, now, reasons, boxedKeys(now, id));
    }
    await page.close();
  }
  { // a level move, by the control that opens a level
    const page = await open(browser, url), opener = page.locator("#diagram button.open, #diagram .opens-mark").first();
    if (await opener.count()) {
      const resting = new Set(await page.evaluate(ringed)), seen = new Set(); // a badge's own ring is its shape, drawn at rest too
      await opener.click();
      for (let i = 0; i < 30; i += 1) { (await page.evaluate(ringed)).filter((one) => !resting.has(one)).forEach((one) => seen.add(one)); await page.waitForTimeout(40); }
      if (seen.size) reasons.push(`move: ${[...seen].slice(0, 3).join(", ")} drew an outline or ring`);
    }
    await page.close();
  }
  const levelNow = (page) => page.evaluate(() => new URLSearchParams(location.hash.slice(1)).get("level") || "");
  for (const scenario of (contract.scenarios || []).slice(0, 1)) { // each step of a scenario, against the level it shows at rest, reached by its own key from the step before
    const bases = {}, tones = new Set();
    for (const [i, step] of scenario.steps.entries()) {
      const label = `scenario step ${i}`, page = await open(browser, `${url}#scenario=${scenario.id}&step=${Math.max(0, i - 1)}`);
      let motion = [];
      if (i > 0) {
        await page.waitForTimeout(SETTLE);
        const before = await levelNow(page);
        await page.keyboard.press("ArrowRight");
        motion = await page.evaluate(running, [MARKS, COLOURS]);
        if (await levelNow(page) !== before) motion = []; // a level move's own staging is the move check's, not the mark's
      }
      if (motion.length) reasons.push(`${label}: ${[...new Set(motion)].slice(0, 3).join("; ")} runs`);
      await page.waitForTimeout(SETTLE);
      const level = await levelNow(page), now = await page.evaluate(snapshot, MARKS);
      stillRunning(label, await page.evaluate(running, [MARKS, COLOURS]));
      (await page.evaluate(() => [...document.querySelectorAll("#diagram :is(.step, .past, .next)")].flatMap((element) => ["step", "past", "next"].filter((tone) => element.classList.contains(tone))))).forEach((tone) => tones.add(tone));
      await page.close();
      if (!bases[level]) { const still = await open(browser, `${url}#level=${level}`); bases[level] = await still.evaluate(snapshot, MARKS); await still.close(); }
      judge(label, bases[level], now, reasons, Object.keys(now).filter((key) => now[key].own && !now[key].dim && /^(div|span)\|/.test(key) && /\|(node|label|edge-label|task)\|/.test(key) && bases[level][key]));
    }
    for (const tone of ["step", "past", "next"]) if (!tones.has(tone)) reasons.push(`scenario: no step marked a record ${tone}`);
  }
  return reasons;
}

(async () => {
  const absent = missing();
  if (absent) { console.log(`FAIL setup: ${absent}`); console.log("FAIL"); process.exit(1); }
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "selection-tint-")), browser = await launch();
  let failed = false;
  try {
    for (const skill of ["system", "flow"]) for (const example of fs.readdirSync(path.join(PLUGIN, "skills", skill, "examples")).sort()) {
      const name = `${skill}/${example}`;
      try {
        const contract = JSON.parse(fs.readFileSync(path.join(PLUGIN, "skills", skill, "examples", example, "contract.json"), "utf8"));
        const reasons = await drive(browser, skill, example, build(skill, example, folder), contract);
        if (reasons.length) failed = true;
        console.log(reasons.length ? `FAIL ${name}: ${[...new Set(reasons)].slice(0, 8).join(" | ")}` : `PASS ${name}`);
      } catch (error) { failed = true; console.log(`FAIL ${name}: ${error.message.split("\n")[0]}`); }
    }
    for (const skill of ["system", "flow"]) if (!named.has(skill)) { failed = true; console.log(`FAIL ${skill}: no card on any example page names a record drawn on its level`); }
  } finally {
    await browser.close();
    fs.rmSync(folder, { recursive: true, force: true });
  }
  console.log(failed ? "FAIL" : "PASS");
  process.exit(failed ? 1 : 0);
})();
