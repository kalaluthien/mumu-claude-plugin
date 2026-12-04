#!/usr/bin/env node
// Run a page runner with the account's home swapped for an empty folder, so playwright-core is missing, and print
// `PASS <step>` or `FAIL <step>: <reason>`, then PASS or FAIL.
//   page sizes  drive-page-sizes.cjs names the folder to install into.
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

const folder = fs.mkdtempSync(path.join(os.tmpdir(), "missing-install-"));
const home = path.join(folder, "home");
const preload = path.join(folder, "swap-home.cjs");
fs.writeFileSync(preload, `const os = require("os");\nconst real = os.userInfo;\nos.userInfo = (...args) => ({ ...real(...args), homedir: ${JSON.stringify(home)} });\n`);
const wanted = `install playwright-core into ${path.join(home, ".local/share/paperwork-playwright")}`;

let failed = false;
try {
  const result = spawnSync(process.execPath, ["-r", preload, path.join(__dirname, "drive-page-sizes.cjs")], { encoding: "utf8" });
  check(result.status === 1, `exit ${result.status}`);
  const lines = result.stdout.split("\n");
  check(lines.some((line) => line.includes(wanted)), `no line says \`${wanted}\`: ${lines.filter((line) => line.startsWith("FAIL")).join(" / ")}`);
  console.log("PASS page sizes");
} catch (error) {
  failed = true;
  console.log(`FAIL page sizes: ${error.message}`);
}
fs.rmSync(folder, { recursive: true, force: true });
console.log(failed ? "FAIL" : "PASS");
process.exit(failed ? 1 : 0);
