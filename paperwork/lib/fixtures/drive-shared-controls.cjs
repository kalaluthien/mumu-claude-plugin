#!/usr/bin/env node
// Build each example contract of system and flow, drive each page in a headless Chromium at 1200 by 800, measure how its shared
// controls look and act, and print `PASS <example>` or `FAIL <example>: <reasons>` per example, then PASS or FAIL.
// Each measured fact of a page is held equal to the same fact of the other skill's first example, so the two kinds of page pass
// only once they act alike; a page with no record that opens another level skips the facts of a level move.
//   button     the record that opens another level carries a `button.open` with an svg icon, labelled Open and a name, and its markup, icon and computed
//              style at rest and hovered match the other kind's.
//   hover      a pointer resting on a node raises the card after a delay of at least two frames, the fastest of five rests the
//              same as the other kind's within 60 ms, since the page's own work after the timer varies, and dims the same share of the records that neither are, nor share an edge with, that node.
//   placement  the card raised by that hover never covers the hovered record, and overlaps no node, edge label with its code line
//              and chips, step number, task bar, milestone or fragment label in sight whenever a spot of the card's size clear of them all exists in the window.
//   move       a level move by the button and one by a double-click on the record run the same scripted animations, among
//              them a leave (opacity ending at 0) and an arrive (opacity starting at 0), with the same timings as the other kind's;
//              under reduced motion they animate opacity alone; each move leaves the address and the view on the opened level.
//   keys       on a focused record, Enter sets `at` to it and, on a record that opens a level, Enter again opens that level;
//              Escape clears `at`; `[` goes back to the previous address and `]` forward again; each time the view shows
//              the address's level and its `at` record's card, alike on both kinds.
//   clicks     a click on a record keeps it (`at` set, the record pinned); a second click, and a click on empty diagram space,
//              let it go (`at` cleared, nothing pinned).
//
// usage: drive-shared-controls.cjs
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");
const { missing, launch } = require(path.join(__dirname, "..", "launch-browser.cjs"));

if (process.argv.length > 2) {
  console.error("usage: drive-shared-controls.cjs");
  process.exit(2);
}
const PLUGIN = path.join(__dirname, "..", "..");
const STYLE = ["width", "height", "border-top-left-radius", "background-color", "color", "border-top-width", "border-top-color", "padding-top", "padding-left", "cursor", "opacity", "transform", "font-size", "font-weight"];
const SHOWN = { opacityProperty: true, visibilityProperty: true };

// Every scripted animation and every CSS animation a page starts is logged, so a level move's leave and arrive can be read.
function record() {
  const name = (element) => element.id ? `#${element.id}` : [element.tagName.toLowerCase(), ...element.classList].join(".");
  window.paperworkMoves = [];
  const animate = Element.prototype.animate;
  Element.prototype.animate = function (keyframes, options) {
    const timing = typeof options === "number" ? { duration: options } : options || {}, frames = Array.isArray(keyframes) ? keyframes : [keyframes || {}];
    const opacity = (frame) => frame && frame.opacity !== undefined ? +[].concat(frame.opacity)[0] : null;
    const properties = [...new Set(frames.flatMap((frame) => Object.keys(frame).filter((key) => !["offset", "easing", "composite"].includes(key))))].sort();
    // a property held at one value, such as a frame placed for 1 ms, moves nothing, so reduced motion may keep it
    const moving = properties.filter((key) => new Set(frames.flatMap((frame) => [].concat(frame[key] ?? []).map(String))).size > 1);
    window.paperworkMoves.push({ target: name(this), properties: properties.join("+"), moving, duration: timing.duration || 0, delay: timing.delay || 0, easing: timing.easing || "linear",
      first: opacity(frames[0]), last: Array.isArray(keyframes) && keyframes.length ? opacity(frames[frames.length - 1]) : [].concat((keyframes || {}).opacity || []).map(Number).pop() ?? null });
    return animate.call(this, keyframes, options);
  };
  document.addEventListener("animationstart", (event) => { const style = getComputedStyle(event.target);
    window.paperworkMoves.push({ target: name(event.target), properties: `css:${event.animationName}`, duration: Number.parseFloat(style.animationDuration) * 1000, delay: Number.parseFloat(style.animationDelay) * 1000, easing: style.animationTimingFunction, moving: ["animation"], first: null, last: null }); }, true);
}

// The contract's levels, each with its node and edge ids, and the record of each level that opens another.
function shape(contract) {
  const levels = contract.levels.map((level) => {
    const nodes = Array.isArray(level.nodes) ? level.nodes.map((node) => typeof node === "string" ? node : node.id) : (contract.nodes || []).filter((node) => node.level === level.id).map((node) => node.id);
    const edges = (contract.edges || []).filter((edge) => edge.level ? edge.level === level.id : nodes.includes(edge.from)).map((edge) => edge.id);
    return { id: level.id, nodes, edges };
  });
  const opens = [...(contract.nodes || []), ...(contract.edges || []), ...contract.levels.flatMap((level) => Array.isArray(level.nodes) ? level.nodes.filter((node) => typeof node === "object") : [])].filter((one) => one.opens);
  const opener = opens.map((one) => ({ id: one.id, opens: one.opens, level: (levels.find((level) => level.nodes.includes(one.id) || level.edges.includes(one.id)) || {}).id })).find((one) => one.level);
  return { levels, opener, edges: new Map((contract.edges || []).map((edge) => [edge.id, edge])) };
}

const address = (tab) => tab.evaluate(() => Object.fromEntries(new URLSearchParams(location.hash.slice(1))));
const plain = (held) => ["level", "at"].map((key) => `${key}=${held[key] || ""}`).join("&");

async function load(tab, page, level) {
  await tab.goto("about:blank");
  await tab.goto(`file://${page}#level=${encodeURIComponent(level)}`);
  await tab.mouse.move(2, 798);
  await tab.waitForTimeout(250);
  await tab.waitForFunction(() => !document.getAnimations().some((one) => one.playState === "running" && one.effect && one.effect.getTiming().iterations !== Infinity) && !document.body.dataset.busy, null, { timeout: 8000 }).catch(() => {});
  await tab.waitForTimeout(250);
}

// The view's fact: the address's level drawn, and its `at` record's card shown, else what differs.
async function view(tab, levels) {
  const held = await address(tab), level = levels.find((one) => one.id === held.level);
  if (!level) return `the address names no level (${JSON.stringify(held)})`;
  const drawn = await tab.evaluate((ids) => ids.filter((id) => document.querySelector(`#stage [data-id="${CSS.escape(id)}"]`)).length, level.nodes);
  const card = await tab.evaluate(() => { const box = document.getElementById("card"); return box.classList.contains("show") && box.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ? box.dataset.for : ""; });
  if (!drawn) return `the view draws no node of ${held.level}, the address's level`;
  if (held.at && card !== held.at) return `the address keeps ${held.at} but the card shows ${card || "nothing"}`;
  return "";
}

// The level-change control of a record: its markup, its icon, and its computed style at rest and hovered.
async function control(tab, id) {
  const selector = `#stage [data-id="${id}"] button.open, #stage [data-id="${id}"] [data-opens], #stage [data-id="${id}"] .opens-mark`;
  const handle = await tab.$(selector);
  if (!handle) return null;
  await handle.scrollIntoViewIfNeeded();
  const read = (element, style) => { const computed = getComputedStyle(element); return Object.fromEntries(style.map((key) => [key, computed.getPropertyValue(key)])); };
  const rest = await handle.evaluate(read, STYLE);
  const shell = await handle.evaluate((element) => `<${element.tagName.toLowerCase()} class="${element.className}" type="${element.getAttribute("type") || ""}" label="${((label) => label.split(" ")[0] + (label.includes(" ") ? " <name>" : ""))(element.getAttribute("aria-label") || "")}">`);
  const icon = await handle.evaluate((element) => { const svg = element.querySelector("svg"); return svg ? svg.outerHTML : `text "${element.textContent.trim()}"`; });
  await handle.hover();
  await tab.waitForTimeout(450);
  const hovered = await handle.evaluate(read, STYLE);
  await tab.mouse.move(2, 798);
  const dense = await handle.evaluate((element) => !!element.closest(".dense"));
  return { selector, shell, icon, rest, hovered, dense, button: shell.startsWith("<button") && shell.includes("open") && icon.startsWith("<svg") };
}

// A pointer rests on NODE: when the card first shows, the share of unrelated records dimmed, and what the card overlaps.
async function hover(tab, node, unrelated) {
  const handle = await tab.$(`#stage [data-id="${node}"]`);
  if (!handle) return { missing: true };
  await handle.scrollIntoViewIfNeeded();
  const looks = () => tab.evaluate((ids) => Object.fromEntries(ids.map((id) => [id, [...document.querySelectorAll(`#stage [data-id="${CSS.escape(id)}"], #stage [data-for="${CSS.escape(id)}"], #stage [data-edge="${CSS.escape(id)}"]`)]
    .flatMap((element) => [element, ...element.querySelectorAll("path, b, span")].slice(0, 4)).map((element) => { const style = getComputedStyle(element); return [style.opacity, style.color, style.backgroundColor, style.borderTopColor, style.stroke].join(" "); }).join("|")])), unrelated);
  const before = await looks();
  await tab.evaluate(() => {
    const box = document.getElementById("card");
    window.paperworkHover = { start: null, raised: null, seen: false };
    addEventListener("pointerover", () => { if (window.paperworkHover.start === null) window.paperworkHover.start = performance.now(); }, true);
    // the raise is the moment the card takes `show`; its fade-in after that is the card's own transition
    new MutationObserver(() => { if (box.classList.contains("show") && window.paperworkHover.raised === null) window.paperworkHover.raised = performance.now(); }).observe(box, { attributes: true, attributeFilter: ["class"] });
    const watch = () => { if (box.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && box.classList.contains("show")) window.paperworkHover.seen = true; else requestAnimationFrame(watch); };
    requestAnimationFrame(watch);
  });
  const box = await handle.boundingBox();
  await tab.mouse.move(box.x + Math.min(12, box.width / 2), box.y + box.height / 2);
  await tab.waitForTimeout(900);
  const timed = await tab.evaluate(() => window.paperworkHover), after = await looks();
  const dimmed = unrelated.filter((id) => before[id] && before[id] !== after[id]).length, present = unrelated.filter((id) => before[id]).length;
  const overlaps = await tab.evaluate((node) => {
    const card = document.getElementById("card").getBoundingClientRect(), meets = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
    const parts = [...document.querySelectorAll("#stage .node, #stage .label[data-edge], #stage .edge-label, #stage .edge-codes, #stage .work-pill, #stage .step-number, #stage .task, #stage .milestone-label, #stage .fragment-kind")]
      .filter((element) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
    const hit = parts.filter((element) => meets(card, element.getBoundingClientRect())).map((element) => element.dataset.id || element.dataset.edge || element.className).filter((id) => id !== undefined);
    if (!hit.length || hit.includes(node)) return hit;
    // a card taller than every gap must cover something; then it is enough that it spares the record it describes
    const rects = parts.map((element) => element.getBoundingClientRect());
    for (let top = 0; top + card.height <= innerHeight; top += 8) for (let left = 0; left + card.width <= innerWidth; left += 8) {
      const spot = { left, top, right: left + card.width, bottom: top + card.height };
      if (!rects.some((rect) => meets(spot, rect))) return hit;
    }
    return [];
  }, node);
  await tab.mouse.move(2, 798);
  return { delay: timed.raised !== null && timed.start !== null && timed.seen ? Math.round(timed.raised - timed.start) : null, share: present ? dimmed / present : null, present, overlaps };
}

// A level move by ACT: the animations it starts, and whether the address and the view land on the opened level.
async function move(tab, page, built, act, reduced) {
  await tab.emulateMedia({ reducedMotion: reduced ? "reduce" : "no-preference" });
  await load(tab, page, built.opener.level);
  await tab.evaluate(() => { window.paperworkMoves.length = 0; });
  const acted = await act().then(() => "", (error) => error.message.split("\n")[0]);
  await tab.waitForTimeout(1400);
  const moves = await tab.evaluate(() => window.paperworkMoves), held = await address(tab), seen = await view(tab, built.levels);
  await tab.emulateMedia({ reducedMotion: "no-preference" });
  const signature = moves.map((one) => `${one.target} ${one.properties} ${one.duration}ms+${one.delay}ms ${one.easing}`).sort();
  return { acted, signature: signature.join("; ") || "none", leave: moves.some((one) => one.last === 0), arrive: moves.some((one) => one.first === 0), fade: moves.length > 0 && moves.every((one) => one.moving.every((key) => key === "opacity")),
    landed: held.level === built.opener.opens ? seen : `the address names ${held.level}, not ${built.opener.opens}` };
}

// The clicks' outcomes, each a line naming what a click did to the address and to the record's pinned mark.
async function clicks(tab, page, level, node) {
  const lines = [], click = async (label, where, want, pinned) => {
    await where();
    await tab.mouse.move(2, 798);
    await tab.waitForTimeout(700);
    const now = plain(await address(tab)), marked = await tab.evaluate((id) => !!document.querySelector(`#stage [data-id="${CSS.escape(id)}"].pinned`), node);
    lines.push(`${label}: ${now === want && marked === pinned ? "as wanted" : `address ${now}, ${marked ? "pinned" : "not pinned"}`}`);
  };
  const record = async () => { const handle = await tab.$(`#stage [data-id="${node}"]`); const box = await handle.boundingBox(); await tab.mouse.click(box.x + Math.min(12, box.width / 2), box.y + box.height / 2); };
  const empty = async () => { // a point of the diagram that no record, label, control or card covers
    const spot = await tab.evaluate(() => { for (let y = 80; y < innerHeight - 20; y += 16) for (let x = 20; x < innerWidth - 20; x += 16) { const hit = document.elementFromPoint(x, y);
      if (hit && hit.closest("#stage") && !hit.closest("[data-id], [data-for], [data-edge], button, a, header, #card, .bar")) return [x, y]; } return null; });
    if (!spot) throw new Error("no empty point in the diagram");
    await tab.mouse.click(spot[0], spot[1]);
  };
  await load(tab, page, level);
  const start = `level=${level}&at=`, kept = `level=${level}&at=${node}`;
  await click("click", record, kept, true);
  await click("click again", record, start, false);
  await click("click", record, kept, true);
  await click("click on empty space", empty, start, false);
  return lines;
}

// The keys' outcomes, each a line naming what the key did to the address and whether the view followed.
async function keys(tab, page, built, level, focus) {
  const lines = [], press = async (key, want) => {
    const before = plain(await address(tab));
    await tab.keyboard.press(key);
    await tab.waitForTimeout(1100);
    const now = plain(await address(tab)), seen = await view(tab, built.levels);
    lines.push(`${key}: ${now === want ? "as wanted" : now === before ? "address unchanged" : `address ${now}`}${seen ? `, ${seen}` : ""}`);
  };
  const focused = async () => tab.evaluate((id) => { const element = document.querySelector(`#stage [data-id="${CSS.escape(id)}"]`); if (!element) return false; element.focus(); return document.activeElement === element; }, focus);
  await load(tab, page, level);
  const start = `level=${level}&at=`, kept = `level=${level}&at=${focus}`;
  lines.push(`focus on ${focus}: ${await focused() ? "taken" : "refused"}`);
  await press("Enter", kept);
  await press("Escape", start);
  await press("[", kept);
  await press("]", start);
  if (built.opener && built.opener.id === focus) {
    await focused();
    await press("Enter", kept);
    await focused();
    await press("Enter", `level=${built.opener.opens}&at=`);
  }
  return lines;
}

async function drive(browser, page, contract) {
  const tab = await browser.newPage({ viewport: { width: 1200, height: 800 }, colorScheme: "light" }), faults = [], built = shape(contract);
  tab.on("pageerror", (error) => faults.push(String(error)));
  await tab.addInitScript(record);
  const facts = { opener: !!built.opener };
  // hover: the first node of the first level with an edge and a record it is not tied to
  const level = built.opener ? built.levels.find((one) => one.id === built.opener.level) : built.levels[0];
  const tied = (node) => new Set([node, ...level.edges.filter((id) => [built.edges.get(id).from, built.edges.get(id).to].includes(node)).flatMap((id) => [id, built.edges.get(id).from, built.edges.get(id).to])]);
  const node = level.nodes.find((id) => tied(id).size > 1 && level.nodes.length + level.edges.length > tied(id).size) || level.nodes[0];
  const unrelated = [...level.nodes, ...level.edges].filter((id) => !tied(node).has(id));
  await load(tab, page, level.id);
  facts.hover = await hover(tab, node, unrelated);
  facts.hover.node = node;
  for (let i = 0; i < 4 && facts.hover.delay !== null; i += 1) { // the fastest of five rests, since a busy machine only ever adds to a timer's delay
    await load(tab, page, level.id);
    const again = await hover(tab, node, unrelated);
    if (again.delay !== null) facts.hover.delay = Math.min(facts.hover.delay, again.delay);
  }
  if (built.opener) {
    await load(tab, page, built.opener.level);
    facts.control = await control(tab, built.opener.id);
    const button = () => facts.control ? tab.click(facts.control.selector, { timeout: 3000 }) : Promise.reject(new Error("no control to click"));
    const twice = async () => { const handle = await tab.$(`#stage [data-id="${built.opener.id}"]`); if (!handle) throw new Error(`${built.opener.id} is not drawn`);
      await handle.scrollIntoViewIfNeeded(); const box = await handle.boundingBox(); await tab.mouse.dblclick(box.x + Math.min(10, box.width / 4), box.y + box.height / 2); };
    facts.button = await move(tab, page, built, button, false);
    facts.double = await move(tab, page, built, twice, false);
    facts.reduced = await move(tab, page, built, button, true);
  }
  facts.clicks = await clicks(tab, page, level.id, node);
  facts.keys = await keys(tab, page, built, built.opener ? built.opener.level : level.id, built.opener ? built.opener.id : node);
  facts.faults = faults;
  await tab.close();
  return facts;
}

// What PAGE's facts break on their own, and where they differ from OTHER's, the first page of the other kind.
function judge(facts, other) {
  const found = { button: [], hover: [], placement: [], move: [], keys: [] }, add = (part, line) => found[part].push(line);
  const differ = (part, what, mine, theirs) => { if (other && mine !== theirs) add(part, `${what} is ${mine} here but ${theirs} on ${other.step}`); };
  const hover = facts.hover, theirs = other ? other.facts : null;
  if (hover.missing) add("hover", `${hover.node} is not drawn`);
  else {
    if (hover.delay === null) add("hover", `a rest on ${hover.node} raises no card`);
    else if (hover.delay < 33) add("hover", `the card rises ${hover.delay} ms after the pointer reaches ${hover.node}, with no rest delay`);
    if (theirs && hover.delay !== null && theirs.hover.delay !== null && Math.abs(hover.delay - theirs.hover.delay) > 60) differ("hover", "the rest delay", `${hover.delay} ms`, `${theirs.hover.delay} ms`);
    if (hover.share === null) add("hover", `no record unrelated to ${hover.node} is drawn`);
    else if (theirs && theirs.hover.share !== null && Math.abs(hover.share - theirs.hover.share) > 0.15) differ("hover", "the share of unrelated records dimmed", hover.share.toFixed(2), theirs.hover.share.toFixed(2));
    if (hover.overlaps.length) add("placement", `the card over ${hover.node} overlaps ${hover.overlaps.slice(0, 4).join(", ")}${hover.overlaps.length > 4 ? ` and ${hover.overlaps.length - 4} more` : ""}`);
  }
  if (facts.opener) {
    const mine = facts.control, peer = theirs && theirs.opener ? theirs : null;
    if (!mine) add("button", "the record that opens a level carries no level-change control");
    else {
      if (!mine.button) add("button", `the level-change control is ${mine.shell} with ${mine.icon.slice(0, 40)}, not a button.open with an svg icon`);
      else if (!mine.shell.includes('label="Open <name>"')) add("button", `its label is ${mine.shell}, not Open and the name of the level it opens`);
      if (peer && peer.control) {
        const short = (icon) => icon.startsWith("<svg") ? `an svg of ${icon.length} characters` : icon;
        differ("button", "its markup", mine.shell, peer.control.shell);
        if (mine.icon !== peer.control.icon) differ("button", "its icon", short(mine.icon), short(peer.control.icon) + (short(mine.icon) === short(peer.control.icon) ? " with other paths" : ""));
        for (const state of ["rest", "hovered"]) { // a dense level shrinks every box, so sizes are held equal only between levels drawn alike
          const keys = STYLE.filter((key) => !(mine.dense !== peer.control.dense && ["width", "height"].includes(key)) && mine[state][key] !== peer.control[state][key]);
          if (keys.length) add("button", `its style ${state === "rest" ? "at rest" : "hovered"} differs from ${other.step}'s in ${keys.map((key) => `${key} (${mine[state][key]} here, ${peer.control[state][key]} there)`).join(", ")}`);
        }
      }
    }
    for (const [name, one] of [["by the button", facts.button], ["by a double-click", facts.double], ["under reduced motion", facts.reduced]]) {
      if (one.acted) add("move", `a move ${name} could not be made: ${one.acted}`);
      if (one.landed) add("move", `a move ${name}: ${one.landed}`);
    }
    if (!facts.button.leave || !facts.button.arrive) add("move", `a move by the button runs ${facts.button.leave ? "" : "no leave"}${!facts.button.leave && !facts.button.arrive ? " and " : ""}${facts.button.arrive ? "" : "no arrive"} animation`);
    if (facts.button.signature !== facts.double.signature) add("move", `a move by the button animates [${facts.button.signature}] but by a double-click [${facts.double.signature}]`);
    if (!facts.reduced.fade) add("move", `under reduced motion a move animates [${facts.reduced.signature}], not a fade alone`);
    if (peer) for (const key of ["button", "reduced"]) differ("move", `a move's animations${key === "reduced" ? " under reduced motion" : ""}`, `[${facts[key].signature}]`, `[${peer[key].signature}]`);
  }
  for (const line of facts.keys) if (!/: (as wanted|taken)$/.test(line)) add("keys", line);
  for (const line of facts.clicks) if (!/: as wanted$/.test(line)) add("keys", line);
  if (theirs) { const mine = facts.keys.map((line) => line.replace(/ on \S+/, "")).slice(0, 5).join("; "), peer = theirs.keys.map((line) => line.replace(/ on \S+/, "")).slice(0, 5).join("; ");
    if (mine !== peer) differ("keys", "what the keys do", `[${mine}]`, `[${peer}]`); }
  if (facts.faults.length) add("keys", `the page threw ${facts.faults[0]}`);
  return Object.entries(found).filter(([, lines]) => lines.length).map(([part, lines]) => `${part}: ${lines.slice(0, 5).join("; ")}${lines.length > 5 ? ` and ${lines.length - 5} more` : ""}`);
}

(async () => {
  if (missing()) { console.log(`FAIL browser: ${missing()}\nFAIL`); process.exit(1); }
  const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "shared-controls-")), browser = await launch();
  const measured = [];
  let failed = false;
  for (const skill of ["system", "flow"]) {
    const folder = path.join(PLUGIN, "skills", skill, "examples");
    for (const name of fs.existsSync(folder) ? fs.readdirSync(folder).sort() : []) {
      const file = path.join(folder, name, "contract.json");
      if (!fs.existsSync(file)) continue;
      const step = `${skill} ${name}`, page = path.join(scratch, `${skill}-${name}.html`);
      const built = spawnSync(path.join(PLUGIN, "skills", skill, "scripts", "make-page.py"), [file, page], { encoding: "utf8" });
      if (built.status !== 0) { failed = true; console.log(`FAIL ${step}: make-page.py refused the contract: ${(built.stdout + built.stderr).trim().split("\n").slice(-3).join(" ")}`); continue; }
      try { measured.push({ skill, step, facts: await drive(browser, page, JSON.parse(fs.readFileSync(file, "utf8"))) }); }
      catch (error) { failed = true; console.log(`FAIL ${step}: ${error.message.split("\n")[0]}`); }
    }
  }
  await browser.close();
  fs.rmSync(scratch, { recursive: true, force: true });
  if (!["system", "flow"].every((skill) => measured.some((one) => one.skill === skill))) { failed = true; console.log("FAIL examples: no measured example page of system or of flow to hold the other to"); }
  for (const one of measured) {
    // the peer is the other kind's first page that opens a level, so the level-move facts have a peer too
    const others = measured.filter((other) => other.skill !== one.skill), other = others.find((other) => other.facts.opener) || others[0];
    const reasons = judge(one.facts, other);
    failed = failed || reasons.length > 0;
    console.log(reasons.length ? `FAIL ${one.step}: ${reasons.join(" | ")}` : `PASS ${one.step}`);
  }
  console.log(failed ? "FAIL" : "PASS");
  process.exit(failed ? 1 : 0);
})();
