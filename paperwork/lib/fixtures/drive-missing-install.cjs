#!/usr/bin/env node
// Run page runners with the account's home swapped for an empty folder, so playwright-core is missing, and print
// `PASS <step>` or `FAIL <step>: <reason>` per step, then PASS or FAIL.
//   page sizes  drive-page-sizes.cjs names the folder to install into.
//   relay       run-relay.cjs prints the line each quoting record of the page-changes example contract states, `<home>`
//               being that home.
//   queue       run-relay.cjs --queue names the same folder.
//   citations   each contract record that cites the loader cites the lines defining what the record states.
//
// usage: drive-missing-install.cjs
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");
const { check } = require(path.join(__dirname, "..", "check-step.cjs"));

if (process.argv.length > 2) {
  console.error("usage: drive-missing-install.cjs");
  process.exit(2);
}
const SYSTEM = path.join(__dirname, "..", "..", "skills", "system");
const RELAY = path.join(SYSTEM, "scripts", "run-relay.cjs");
const CONTRACT = path.join(SYSTEM, "examples", "page-changes", "contract.json");

const LOADER = path.join(__dirname, "..", "launch-browser.cjs");
// the contract records that quote the relay's setup line
const QUOTING = ["e2e-run", "run-needs-browser"];
// the loader names each contract record that cites it states
const CITED = { "headless-browser": ["INSTALL", "PLAYWRIGHT", "headlessShell"], "tools-assumed": ["binary"] };

const folder = fs.mkdtempSync(path.join(os.tmpdir(), "missing-install-"));
const home = path.join(folder, "home");
const preload = path.join(folder, "swap-home.cjs");
fs.writeFileSync(preload, `const os = require("os");\nconst real = os.userInfo;\nos.userInfo = (...args) => ({ ...real(...args), homedir: ${JSON.stringify(home)} });\n`);
const wanted = `install playwright-core into ${path.join(home, ".local/share/relay-playwright")}`;

const run = (...args) => {
  const result = spawnSync(process.execPath, ["-r", preload, ...args], { encoding: "utf8" });
  check(result.status === 1, `exit ${result.status}`);
  return result.stdout.split("\n");
};
const records = (value) => value && typeof value === "object" ? [value, ...Object.values(value).flatMap(records)] : [];
const names = (lines) => check(lines.some((line) => line.includes(wanted)), `no line says \`${wanted}\`: ${lines.filter((line) => line.startsWith("FAIL")).join(" / ")}`);
const texts = (value) => typeof value === "string" ? [value] : value && typeof value === "object" ? Object.values(value).flatMap(texts) : [];

const definedAt = (name) => fs.readFileSync(LOADER, "utf8").split("\n").findIndex((line) => new RegExp(`^\\s*(const|function) ${name}\\b`).test(line)) + 1;

const steps = [
  ["page sizes", () => names(run(path.join(__dirname, "drive-page-sizes.cjs")))],
  ["relay", () => {
    const lines = run(RELAY);
    names(lines);
    const contract = JSON.parse(fs.readFileSync(CONTRACT, "utf8"));
    for (const line of texts(contract).flatMap((text) => text.match(/FAIL setup: (?!<reason>)[^`]+/g) || []))
      check(lines.includes(line.replaceAll("<home>", home)), `the contract quotes \`${line}\``);
    for (const id of QUOTING) {
      const said = records(contract).filter((record) => record.id === id).flatMap((record) => texts(record.info));
      check(said.some((text) => lines.some((line) => line.startsWith("FAIL setup:") && text.includes(`\`${line.replaceAll(home, "<home>")}\``))), `${id} does not quote the printed setup line`);
    }
  }],
  ["queue", () => names(run(RELAY, "--queue", path.join(folder, "queue")))],
  ["citations", () => {
    const cited = Object.fromEntries(records(JSON.parse(fs.readFileSync(CONTRACT, "utf8")))
      .map((record) => [record.id, [].concat(record.evidence || []).filter((entry) => String(entry).startsWith("src-launch:"))])
      .filter(([, entries]) => entries.length));
    const defined = Object.fromEntries(Object.entries(CITED).map(([id, loaderNames]) => [id, loaderNames.map((name) => `src-launch:${definedAt(name)}`)]));
    check(JSON.stringify(cited) === JSON.stringify(defined), `cited ${JSON.stringify(cited)}, defined at ${JSON.stringify(defined)}`);
  }],
];

let failed = false;
for (const [name, step] of steps) {
  try {
    step();
    console.log(`PASS ${name}`);
  } catch (error) {
    failed = true;
    console.log(`FAIL ${name}: ${error.message}`);
  }
}
fs.rmSync(folder, { recursive: true, force: true });
console.log(failed ? "FAIL" : "PASS");
process.exit(failed ? 1 : 0);
