#!/usr/bin/env node
// Run page runners with the account's home swapped for an empty folder, so playwright-core is missing, and print
// `PASS <step>` or `FAIL <step>: <reason>` per step, then PASS or FAIL.
//   page sizes  drive-page-sizes.cjs names the folder to install into.
//   relay       run-relay.cjs prints the line the page-changes example contract quotes, `<home>` being that home.
//   queue       run-relay.cjs --queue names the same folder.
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
const names = (lines) => check(lines.some((line) => line.includes(wanted)), `no line says \`${wanted}\`: ${lines.filter((line) => line.startsWith("FAIL")).join(" / ")}`);
const texts = (value) => typeof value === "string" ? [value] : value && typeof value === "object" ? Object.values(value).flatMap(texts) : [];

const steps = [
  ["page sizes", () => names(run(path.join(__dirname, "drive-page-sizes.cjs")))],
  ["relay", () => {
    const lines = run(RELAY);
    names(lines);
    const quoted = texts(JSON.parse(fs.readFileSync(CONTRACT, "utf8"))).flatMap((text) => text.match(/FAIL setup: install playwright-core[^`]+/g) || []);
    check(quoted.length, "the contract quotes no setup line");
    for (const line of quoted) check(lines.includes(line.replaceAll("<home>", home)), `the contract quotes \`${line}\``);
  }],
  ["queue", () => names(run(RELAY, "--queue", path.join(folder, "queue")))],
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
