#!/usr/bin/env node
// Open the page of each example contract in a headless Chromium, as file://, at 1024 by 768, 1440 by 900 and
// 1920 by 1080 pixels, and drive it as a person with a pointer and a keyboard would.
// Each page's timers run on a clock the run turns forward, so a step waits on the page and never sleeps.
//
// usage: run-page.cjs [diagram]
// usage: run-page.cjs steps   print the step words, one per line
// With no word it runs its one step; it prints `PASS <step>` or `FAIL <step>: <reason>` per step with the
// step's seconds, then `PASS in <seconds> s` or `FAIL in <seconds> s` for the whole run, and exits 1 on a failure
// and 2 on a word it does not know.
//   diagram  make-page.py builds each example's page and it equals the built page kept beside the contract; a
//            contract the checker refuses builds none; the relay page checker prints `follows`; each level fills the
//            window, draws each node as a rectangle with its label and tag, none over another, nothing outside the
//            window, each state inside its region, one anchor per node, edge and area; no console error, no request;
//            no edge label shows a brace or a backtick and no card's address an unresolved `{record-id}` or a
//            backtick, printed as `<n> edge labels and <m> card addresses read, none with a brace or a backtick`; every
//            card row of a record whose contract text holds a backtick shows none, printed as `<k> card rows with a code
//            span read, none with a backtick`, the card's heading counted as a row; on a copy of the second example
//            whose every node label holds a code span, no crumb, scenario title, next-level
//            hint, step or open button tooltip or card heading shows a backtick, printed as `<j> titles, tooltips and
//            card headings read on a copy whose every label holds a code span, none with a backtick`.
// The browser is the one ../../../lib/launch-browser.cjs starts.
const fs = require("fs");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const browsers = require(path.join(__dirname, "..", "..", "..", "lib", "launch-browser.cjs"));
const { check, python } = require(path.join(__dirname, "..", "..", "..", "lib", "check-step.cjs"));
const SIZES = [[1024, 768], [1440, 900], [1920, 1080]];
const STEPS = ["diagram"];
const asked = process.argv.slice(2);
if (asked.length === 1 && asked[0] === "steps") { // a check that runs each step on its own, so a change reruns only the steps it feeds
  console.log(STEPS.join("\n"));
  process.exit(0);
}
if (asked.some((word) => !STEPS.includes(word))) {
  console.error("usage: run-page.cjs " + STEPS.map((word) => `[${word}]`).join(" "));
  process.exit(2);
}

const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "system-page-"));
const examples = fs.readdirSync(path.join(ROOT, "examples")).filter((name) => fs.existsSync(path.join(ROOT, "examples", name, "contract.json"))).sort()
  .map((name) => ({ name, source: path.join(ROOT, "examples", name, "contract.json"), kept: path.join(ROOT, "examples", name, "page.html"), built: path.join(scratch, name + ".html") }));

function make(example) { // the page of one contract file, and what its page data says of each record
  const made = python(path.join(ROOT, "scripts", "make-page.py"), example.source, example.built);
  check(made.status === 0, `make-page.py refused ${example.name}: ${(made.stdout + made.stderr).split("\n")[0]}`);
  example.contract = JSON.parse(fs.readFileSync(example.built, "utf8").match(/<script type="application\/json" id="page-data">([\s\S]*?)<\/script>/)[1]);
  example.levelOf = {};
  for (const level of example.contract.levels) {
    example.levelOf[level.id] = level.id;
    for (const kind of ["nodes", "edges", "areas"]) for (const record of level[kind] || []) example.levelOf[record.id] = level.id;
  }
  const names = {};
  for (const level of example.contract.levels) for (const node of level.nodes) names[node.id] = node.label;
  const shown = (text) => text.replace(/\{([a-z0-9-]+)\}/g, (whole, id) => names[id] || whole).replace(/`/g, ""); // a text as the page draws it: each named record by its label, code with no backticks
  for (const level of example.contract.levels) { level.shown = shown(level.title); for (const edge of level.edges || []) edge.shown = shown(edge.label); }
  return example;
}
const build = (wanted) => wanted.forEach(make);

async function open(browser, example, size, options = {}) {
  const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, reducedMotion: options.still ? "reduce" : "no-preference", colorScheme: options.scheme || "light" });
  const page = await context.newPage();
  page.faults = [];
  page.asked = [];
  page.on("console", (message) => message.type() === "error" && page.faults.push(message.text()));
  page.on("pageerror", (error) => page.faults.push(String(error)));
  page.on("request", (request) => { if (!request.url().startsWith("file://" + example.built)) page.asked.push(request.url()); });
  await page.clock.install(); // the page's timers then run on a clock a step can turn forward, so no step sleeps
  if (options.held) await page.clock.pauseAt(Date.now() + 1000); // and only when it does, so a busy machine that slows the pointer leaves the page's time as it is
  await page.goto("file://" + example.built + (options.at || ""));
  await rest(page);
  return page;
}
const rest = async (page) => { // a move under way is carried to its end, since what a step reads is where the page comes to rest
  await page.evaluate(() => document.getAnimations().forEach((one) => { try { one.finish(); } catch (error) { /* one that never ends has no end to reach */ } }));
  await page.waitForFunction(() => document.body.dataset.busy === "", null, { timeout: 5000 });
  await page.clock.fastForward(40);
};

// What is wrong with the level the page shows, or nothing.
const drawn = (page, level) => page.evaluate((level) => {
  const box = (element) => element.getBoundingClientRect(), stage = document.getElementById("stage");
  const words = (tag) => tag.replace(/[A-Z]/g, (letter) => " " + letter.toLowerCase()); // a tag is shown as the words its id joins
  const one = (id) => { const found = stage.querySelectorAll(`[data-id="${id}"]`); return found.length === 1 ? found[0] : null; };
  const inside = (rect, frame, slack = 0.5) => rect.left >= frame.left - slack && rect.top >= frame.top - slack && rect.right <= frame.right + slack && rect.bottom <= frame.bottom + slack;
  const whole = { left: 0, top: 0, right: innerWidth, bottom: innerHeight }, main = box(document.getElementById("diagram"));
  if (main.width * main.height < innerWidth * innerHeight * 0.8) return "the diagram covers under four fifths of the window";
  if (main.left > 0 || main.right < innerWidth) return "something sits beside the diagram";
  if (document.querySelector("nav:not(#crumbs), aside:not(#card)")) return "the page holds a menu or a panel";
  const rects = [];
  for (const node of level.nodes) {
    const card = one(node.id);
    if (!card) return `node ${node.id} has not one anchor`;
    const rect = box(card), style = getComputedStyle(card), name = card.querySelector("b");
    if (rect.width < 40 || rect.height < 20) return `node ${node.id} is not drawn`;
    const corners = [style.borderTopLeftRadius, style.borderBottomRightRadius].map((value) => { const [across, down = across] = value.split(" "); return [across.endsWith("%") ? parseFloat(across) / 100 * card.offsetWidth : parseFloat(across), parseFloat(down)]; });
    if (style.clipPath !== "none" || corners.some(([across, down]) => 2 * down >= card.offsetHeight || 2 * across > card.offsetWidth || (node.tag !== "dataStore" && 2 * across >= card.offsetWidth))) return `node ${node.id} is not a rectangle`; // its sides stay straight, and its top and bottom too but a data store's
    if (name.textContent !== node.label || name.scrollWidth > name.clientWidth || box(name).top < rect.top || box(card.querySelector("small")).bottom > rect.bottom) return `node ${node.id} does not show its whole label`;
    if (card.querySelector("small").textContent !== words(node.tag)) return `node ${node.id} does not show its tag`;
    if (!inside(rect, whole)) return `node ${node.id} is outside the window`;
    for (const other of rects) if (rect.left < other.rect.right && other.rect.left < rect.right && rect.top < other.rect.bottom && other.rect.top < rect.bottom) return `node ${node.id} is over ${other.id}`;
    rects.push({ id: node.id, rect });
  }
  for (const area of level.areas || []) {
    const frame = one(area.id);
    if (!frame) return `area ${area.id} has not one anchor`;
    if (!inside(box(frame), whole)) return `area ${area.id} is outside the window`;
    if (!frame.textContent.includes(area.label) || !frame.textContent.includes(words(area.tag))) return `area ${area.id} does not show its label and tag`;
    for (const node of level.nodes) if (node.area === area.id && !inside(box(one(node.id)), box(frame))) return `node ${node.id} is outside its area ${area.id}`;
  }
  for (const edge of level.edges || []) {
    const drawn = one(edge.id);
    if (!drawn) return `edge ${edge.id} has not one anchor`;
    if (!inside(box(drawn.querySelector("path.line")), whole, 2)) return `edge ${edge.id} leaves the window`;
    const label = stage.querySelector(`.label[data-edge="${edge.id}"]`);
    const said = label && [...label.childNodes].filter((part) => !(part.classList && part.classList.contains("claims"))).map((part) => part.textContent).join(""); // the label's words, its badges apart
    if (!label || said !== edge.shown) return `edge ${edge.id} has no label`;
    if (!label.classList.contains("tucked") && !inside(box(label), whole)) return `the label of edge ${edge.id} is outside the window`;
  }
  return "";
}, level);

// ---- diagram ----
const quiet = (page, where) => check(!page.faults.length, `${where} wrote to the console: ${page.faults[0]}`);
const grouped = (level) => [["node", level.nodes], ["edge", level.edges || []], ["area", level.areas || []]];

async function diagram(browser) {
  const read = { labels: 0, addresses: 0, rows: 0 }; // what was read for a code mark
  for (const example of examples) {
    check(fs.existsSync(example.kept), `${example.name} keeps no built page`);
    check(fs.readFileSync(example.kept, "utf8") === fs.readFileSync(example.built, "utf8"), `${example.name}'s kept page differs from the one make-page.py builds`);
    const followed = python(path.join(ROOT, "scripts", "check-page.py"), example.built);
    check(followed.status === 0 && followed.stdout.trim() === "follows", `the relay page checker says of ${example.name}: ${followed.stdout.trim().split("\n")[0]}`);
  }
  const refused = path.join(scratch, "refused.json"), unbuilt = path.join(scratch, "refused.html");
  const broken = JSON.parse(fs.readFileSync(examples[0].source, "utf8"));
  broken.edges[0].to = "no-such-node";
  fs.writeFileSync(refused, JSON.stringify(broken));
  check(python(path.join(ROOT, "scripts", "make-page.py"), refused, unbuilt).status === 1 && !fs.existsSync(unbuilt), "a contract the checker refuses built a page");
  await Promise.all(SIZES.flatMap((size) => examples.map(async (example) => {
    const page = await open(browser, example, size, { still: true });
    for (const level of example.contract.levels) {
      await page.goto("file://" + example.built + "#level=" + level.id);
      await rest(page);
      const labels = await page.evaluate(() => [...document.querySelectorAll("#stage .label")].map((label) => label.textContent)), marked = labels.find((text) => /[{}`]/.test(text));
      read.labels += labels.length;
      check(!marked, `${example.name} ${level.id} at ${size.join("x")}: an edge label reads ${marked}`);
      const fault = await drawn(page, level);
      check(!fault, `${example.name} ${level.id} at ${size.join("x")}: ${fault}`);
      for (const [kind, group] of grouped(level)) for (const record of group) {
        const spans = size === SIZES[0] && JSON.stringify([record.label, record.title, record.info || {}]).includes("`"); // a row's text is the same at every size
        if (!(record.info || {}).address && !spans) continue;
        await page.goto("file://" + example.built + "#level=" + level.id + "&at=" + record.id);
        await rest(page);
        const rows = new Map();
        for (let leaf = 0; leaf < 12; leaf++) { // the card's pages turned until the last row shows
          const shown = await page.evaluate(() => ({ rows: [["heading", document.querySelector("#card h2").textContent], ...[...document.querySelectorAll("#card dl > div")].map((one) => [one.querySelector("dt").textContent, one.querySelector("dd").textContent])], turn: (document.querySelector("#card .turn") || {}).textContent || "" }));
          for (const [name, text] of shown.rows) rows.set(name, text);
          const [, to, all] = shown.turn.match(/–(\d+) of (\d+)/) || [];
          if (!to || to === all) break;
          await page.evaluate(() => document.querySelector("#card .turn").click()); // a pointer brought onto a card lays it out again, which may drop the button a pointer click waits on
        }
        if ((record.info || {}).address) {
          const address = rows.has("address") ? rows.get("address") : null;
          check(address !== null && !/\{[a-z0-9-]+\}|`/.test(address), `${example.name} ${kind} ${record.id} at ${size.join("x")}: its card's address reads ${address}`);
          read.addresses += 1;
        }
        if (spans) for (const [name, text] of rows) {
          check(!text.includes("`"), `${example.name} ${kind} ${record.id}: its card's ${name} row reads ${text}`);
          read.rows += 1;
        }
      }
    }
    quiet(page, `${example.name} at ${size.join("x")}`);
    check(!page.asked.length, `${example.name} at ${size.join("x")} asked for ${page.asked[0]}`);
    await page.context().close();
  })));
  read.titles = await spans(browser);
  console.log(`${read.labels} edge labels and ${read.addresses} card addresses read, none with a brace or a backtick`);
  console.log(`${read.rows} card rows with a code span read, none with a backtick`);
  console.log(`${read.titles} titles, tooltips and card headings read on a copy whose every label holds a code span, none with a backtick`);
}
async function spans(browser) { // a copy of the second example whose every node label holds a code span, walked step by step
  const example = examples[1], flat = JSON.parse(fs.readFileSync(example.source, "utf8"));
  for (const node of flat.nodes) node.label += " `mark`";
  const copy = { name: example.name + "-marked", source: path.join(scratch, example.name + "-marked.json"), built: path.join(scratch, example.name + "-marked.html") };
  fs.writeFileSync(copy.source, JSON.stringify(flat));
  make(copy);
  const page = await open(browser, copy, SIZES[0], { still: true }), texts = () => page.evaluate(() => [...document.querySelectorAll("#crumbs, #play .title, #onto:not([hidden]), #card.show h2")].map((one) => one.textContent)
    .concat([...document.querySelectorAll("#play .dots [title], #stage .open")].flatMap((one) => [one.title, one.getAttribute("aria-label") || ""])));
  let read = 0;
  const clean = async (where) => { const seen = await texts(); read += seen.length; const marked = seen.find((text) => text.includes("`")); check(!marked, `${copy.name} ${where}: a reader sees ${marked}`); };
  for (const scenario of copy.contract.scenarios || []) {
    await page.goto("file://" + copy.built + "#scenario=" + scenario.id + "&step=0&level=" + copy.levelOf[scenario.steps[0].at]);
    await rest(page);
    for (let i = 0; i < scenario.steps.length; i++) {
      if (i) { await page.keyboard.press("ArrowRight"); await rest(page); }
      await clean(`scenario ${scenario.id} step ${i}`);
    }
  }
  for (const level of copy.contract.levels) for (const node of level.nodes) {
    await page.goto("file://" + copy.built + "#level=" + level.id + "&at=" + node.id);
    await rest(page);
    await clean(`node ${node.id}`);
  }
  quiet(page, copy.name);
  await page.context().close();
  return read;
}

async function main() {
  if (browsers.missing()) {
    console.log(`FAIL setup: ${browsers.missing()}`);
    return 1;
  }
  let failed = 0, browser = null;
  try {
    const names = asked.length ? asked : STEPS;
    build(examples);
    browser = await browsers.launch();
    const steps = { diagram };
    for (const name of names) { // one step at a time, since pages that share a busy machine miss the pointer's timing
      const started = Date.now(), line = await steps[name](browser).then(() => `PASS ${name}`, (error) => `FAIL ${name}: ${error.message.split("\n")[0]}`);
      failed += line.startsWith("FAIL");
      console.log(`${line} (${((Date.now() - started) / 1000).toFixed(1)} s)`);
    }
  } catch (error) {
    failed += 1;
    console.log(`FAIL setup: ${error.message.split("\n")[0]}`);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(scratch, { recursive: true, force: true });
  }
  console.log(`${failed ? "FAIL" : "PASS"} in ${process.uptime().toFixed(1)} s`);
  return failed ? 1 : 0;
}

main().then((code) => process.exit(code));
