// Runs the script of curated.html with a minimal DOM.
const assert = require("node:assert/strict");
const { test } = require("node:test");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const html = fs.readFileSync(path.join(__dirname, "curated.html"), "utf8");
const [script] = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);
const ids = new Set([...html.matchAll(/ id="([^"]+)"/g)].map(match => match[1]));

class Element {
  constructor() {
    this.children = [];
    this.style = {};
    this.listeners = {};
    this.textContent = "";
    this.hidden = false;
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  addEventListener(type, listener) { this.listeners[type] = listener; }
  get options() { return this.children; }
}
class Option extends Element {
  constructor(text, value) { super(); this.textContent = text; this.value = value; }
}

const metric = (scale, histogram) => ({ histogram, min: scale, p10: 2 * scale, p25: 3 * scale,
  p50: 4 * scale, p75: 5 * scale, p90: 6 * scale, max: 7 * scale, mean: 4.5 * scale });
const level = (selected, metrics) => ({ selected, count: selected, metrics });
// The first level has points, the others nodes, and all have given cells.
function statistics(levels) {
  const details = factor => Object.fromEntries(levels.map((name, i) => [name,
    level(10 * (i + 1), {
      [i ? "nodes_visited" : "points"]: metric(1000 * factor, [1, 0, 100]),
      given_count: metric(factor, [2, 2]),
    })]));
  const sizes = { 4: details(4), 5: details(5) };
  return { sizes, details: { all: details(1), ...sizes } };
}
const banks = {
  v3: statistics(["easy", "extreme_2plus"]),
  v1: statistics(["easy", "hard", "extreme_plus"]),
};

// Answers of fetch wait in `requests` until the test sends them.
function openPage(address) {
  const elements = new Map();
  const $ = id => {
    assert.ok(ids.has(id), `curated.html has no #${id}`);
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  $("bank").children = ["v3", "v1"].map(name => new Option(name, name));
  $("size").children = ["all", 4, 5].map(size => new Option(String(size), String(size)));
  $("size").value = "all";
  $("difficulty").children = [new Option("All difficulties", "all")];
  $("difficulty").value = "all";
  const requests = [], pushed = [], errors = [], listeners = {};
  const location = { href: address, get search() { return new URL(this.href).search; } };
  const context = vm.createContext({
    document: { getElementById: $, createElement: () => new Element() },
    window: { addEventListener: (type, listener) => { listeners[type] = listener; } },
    history: { pushState: (_state, _title, url) => {
      pushed.push(String(url));
      location.href = String(url);
    } },
    location, Option, URL, URLSearchParams, AbortController,
    console: { error: error => errors.push(error) },
    fetch: (url, { signal }) => new Promise((resolve, reject) => {
      requests.push({ url, signal, reject,
        answer: (data, status = 200) => resolve({ ok: status === 200, status, json: async () => data }),
        answerHeaders: body => resolve({ ok: true, status: 200, json: () => body }) });
      signal.addEventListener("abort", () => reject(signal.reason));
    }),
  });
  vm.runInContext(script, context);
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const select = (id, value) => { $(id).value = value; $(id).listeners.change(); };
  return { $, requests, pushed, errors, listeners, location, settle, select };
}

const address = "https://example.com/curated/";
const rows = page => page.$("chart").children.map(line =>
  [line.children[0].textContent, line.children[2].textContent]);
const texts = (page, id) => page.$(id).children.map(child => child.textContent);

test("loads the first bank and shows the counts of all levels", async () => {
  const page = openPage(address);
  assert.equal(page.requests[0].url, "../assets/puzzles/curated/v3/statistics.json");
  assert.equal(page.$("difficulty").disabled, true);
  page.requests[0].answer(banks.v3);
  await page.settle();
  assert.deepEqual(rows(page), [["easy", "20"], ["Extreme++", "40"]]);
  assert.deepEqual(page.$("chart").children.map(line => line.children[1].children[0].style.width),
    ["50%", "100%"]);
  assert.equal(page.$("message").textContent, "60 puzzles");
  assert.equal(page.$("difficulty").disabled, false);
  assert.deepEqual([page.$("overview").hidden, page.$("details").hidden, page.$("note").hidden],
    [false, true, false]);
  assert.equal(page.$("browse-bank").href, "../assets/puzzles/curated/v3/");
  page.select("size", "4");
  assert.equal(page.$("message").textContent, "30 puzzles");
});

test("a level shows the percentiles and the histogram of the chosen metric", async () => {
  const page = openPage(address);
  page.requests[0].answer(banks.v3);
  await page.settle();
  page.select("difficulty", "easy");
  assert.deepEqual([page.$("details").hidden, page.$("note").hidden], [false, true]);
  assert.deepEqual(rows(page), [["easy", "20"]]);
  assert.deepEqual(Array.from(page.$("metric").options, option => option.textContent),
    ["Points (solver work)", "Given cells"]);
  const cells = () => page.$("percentiles").children[0].children.map(cell => cell.textContent);
  assert.deepEqual(cells(), ["points", "1,000", "2,000", "3,000", "4,000", "5,000", "6,000",
    "7,000", "4,500"]);
  assert.deepEqual([page.$("minLabel").textContent, page.$("maxLabel").textContent],
    ["1,000", "7,000"]);
  // Few puzzles still get a visible bar.
  assert.deepEqual(page.$("plot").children.map(bar => [bar.style.height, bar.title]),
    [["2%", "1 puzzles"], ["0%", "0 puzzles"], ["100%", "100 puzzles"]]);
  page.select("size", "4");
  assert.equal(cells()[1], "4,000");
  page.select("size", "all");
  page.select("metric", "given_count");
  assert.deepEqual(cells().slice(0, 2), ["given count", "1"]);
  // The metric stays chosen if the next level has it.
  page.select("difficulty", "extreme_2plus");
  assert.deepEqual(texts(page, "metric"), ["Total nodes", "Given cells"]);
  assert.equal(page.$("metric").value, "given_count");
  page.select("metric", "nodes_visited");
  page.select("difficulty", "easy");
  assert.equal(page.$("metric").value, "points");
});

test("switching the bank aborts the pending request and updates the address", async () => {
  const page = openPage(address);
  page.select("bank", "v1");
  assert.equal(page.requests[0].signal.aborted, true);
  assert.deepEqual(page.pushed, [address + "?bank=v1"]);
  page.requests[1].answer(banks.v1);
  await page.settle();
  assert.deepEqual(rows(page).map(row => row[0]), ["easy", "hard", "Extreme+"]);
  assert.deepEqual(page.errors, []);
});

test("a late answer for the previous bank is ignored", async () => {
  const page = openPage(address);
  let sendBody;
  page.requests[0].answerHeaders(new Promise(resolve => { sendBody = resolve; }));
  await page.settle();
  page.select("bank", "v1");
  sendBody(banks.v3);
  await page.settle();
  assert.equal(page.$("message").textContent, "Loading statistics…");
  assert.equal(page.$("difficulty").disabled, true);
});

test("a level that the new bank lacks is reset, others are kept", async () => {
  const page = openPage(address + "?bank=v1");
  assert.match(page.requests[0].url, /\/v1\//);
  page.requests[0].answer(banks.v1);
  await page.settle();
  page.select("difficulty", "easy");
  page.select("bank", "v3");
  page.requests[1].answer(banks.v3);
  await page.settle();
  assert.equal(page.$("difficulty").value, "easy");
  assert.deepEqual(texts(page, "difficulty"), ["All difficulties", "easy", "Extreme++"]);
  page.select("bank", "v1");
  page.requests[2].answer(banks.v1);
  await page.settle();
  page.select("difficulty", "hard");
  page.select("bank", "v3");
  page.requests[3].answer(banks.v3);
  await page.settle();
  assert.equal(page.$("difficulty").value, "all");
});

test("the back button and unknown banks select a bank without a new history entry", async () => {
  const page = openPage(address + "?bank=unknown");
  assert.equal(page.$("bank").value, "v3");
  page.location.href = address + "?bank=v1";
  page.listeners.popstate();
  assert.equal(page.$("bank").value, "v1");
  assert.match(page.requests[1].url, /\/v1\//);
  assert.deepEqual(page.pushed, []);
});

test("a failed request shows an error", async () => {
  const page = openPage(address);
  page.requests[0].answer(banks.v3, 404);
  await page.settle();
  assert.equal(page.$("message").textContent, "Unable to load statistics.");
  assert.equal(page.$("overview").hidden, true);
  assert.equal(page.errors.length, 1);
});
