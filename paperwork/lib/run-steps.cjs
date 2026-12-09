// The shell both skills' page runners share: asked reads the command line against the runner's STEPS, answering `steps` by
// listing them and any other word it does not know by the usage, and gives the steps to run; watch keeps what a page logs as an
// error and what it asks for beyond its own file; run starts the browser, runs each step in turn, prints PASS or FAIL for each
// and in all, drops the scratch folder and gives the exit status.
const fs = require("fs");
const path = require("path");
const browsers = require(path.join(__dirname, "launch-browser.cjs"));

function asked(steps) {
  const words = process.argv.slice(2);
  if (words.length === 1 && words[0] === "steps") { // a check that runs each step on its own, so a change reruns only the steps it feeds
    console.log(steps.join("\n"));
    process.exit(0);
  }
  if (words.some((word) => !steps.includes(word))) {
    console.error("usage: run-page.cjs " + steps.map((word) => `[${word}]`).join(" "));
    process.exit(2);
  }
  return words.length ? words : steps;
}

function watch(page, built) {
  page.faults = [];
  page.asked = [];
  page.on("console", (message) => message.type() === "error" && page.faults.push(message.text()));
  page.on("pageerror", (error) => page.faults.push(String(error)));
  page.on("request", (request) => { if (!request.url().startsWith("file://" + built)) page.asked.push(request.url()); });
}

async function run(names, steps, scratch, prepare = () => {}) {
  if (browsers.missing()) {
    console.log(`FAIL setup: ${browsers.missing()}`);
    fs.rmSync(scratch, { recursive: true, force: true });
    return 1;
  }
  let failed = 0, browser = null;
  try {
    prepare();
    browser = await browsers.launch();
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

module.exports = { asked, watch, run };
