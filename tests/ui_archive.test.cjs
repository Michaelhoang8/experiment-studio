// Execute the actual UI handlers with controlled host-side response ordering.
// These doubles test async ownership, not browser layout or DOM compatibility.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");
const assert = require("node:assert/strict");

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}

class Element {
  constructor(tag = "div") {
    this.tag = tag;
    this.children = [];
    this.dataset = {};
    this.attributes = {};
    this.style = {};
    this.value = "";
    this.textContent = "";
    this.classList = { add() {}, remove() {}, toggle() {} };
  }
  setAttribute(key, value) {
    this.attributes[key] = String(value);
  }
  removeAttribute(key) {
    delete this.attributes[key];
  }
  append(...values) {
    this.children.push(...values);
  }
  replaceChildren(...values) {
    this.children = values;
  }
  addEventListener() {}
}

function harness() {
  const elements = new Map();
  const get = (id) => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  get("alpha").value = "0.05";
  get("quality").value = "eligible";
  get("partition").value = "all";
  const context = vm.createContext({
    document: {
      getElementById: get,
      createElement: (tag) => new Element(tag),
      createElementNS: (_, tag) => new Element(tag),
      querySelectorAll: () => [],
      body: new Element("body"),
    },
    Intl,
    URLSearchParams,
    console,
    setTimeout,
    clearTimeout,
    crypto: { randomUUID: () => "controlled-request-id" },
    fetch: () => new Promise(() => {}),
  });
  const source = fs.readFileSync(path.join(__dirname, "../web/app.js"), "utf8");
  vm.runInContext(
    source +
      "\nglobalThis.api = {state, loadList, selectExperiment, loadDetail, loadPlan, savePlan, freezePlan, chartLine, renderAnalysis};",
    context,
  );
  vm.runInContext(
    "renderAnalysis = () => {}; renderPlan = () => {}; savedPlans = async () => {}; request = (...args) => globalThis.testRequest(...args);",
    context,
  );
  return {
    context,
    api: context.api,
    get,
    request(fn) {
      context.testRequest = fn;
    },
  };
}

function report(id, baseline = "fixture:1") {
  return {
    experiment: { id, created_date: "2014-02-01", partition: "controlled" },
    arms: [{ uid: baseline, ordinal: 1 }],
    baseline_uid: baseline,
    eligible: true,
    blockers: [],
  };
}

test("an older experiment response cannot replace a later explicit selection", async () => {
  const h = harness();
  const older = deferred(),
    newer = deferred();
  h.request((url) => (url.includes("/older?") ? older.promise : newer.promise));
  h.get("notice").textContent = "Version frozen for an earlier experiment";
  const a = h.api.selectExperiment("older");
  assert.equal(h.get("notice").textContent, "");
  const b = h.api.selectExperiment("newer");
  newer.resolve(report("newer"));
  await b;
  older.resolve(report("older"));
  await a;
  assert.equal(h.api.state.selected, "newer");
  assert.equal(h.api.state.report.experiment.id, "newer");
  assert.match(h.get("export").href, /newer\/export/);
});

test("starting a new comparison clears the export before the response arrives", async () => {
  const h = harness();
  h.get("export").attributes.href = "/old-export";
  h.api.state.selected = "test";
  const pending = deferred();
  h.request(() => pending.promise);
  const run = h.api.loadDetail("fixture:2");
  assert.equal(h.get("export").attributes.href, undefined);
  assert.equal(h.api.state.report, null);
  pending.resolve(report("test", "fixture:2"));
  await run;
  assert.equal(h.api.state.report.baseline_uid, "fixture:2");
});

test("a pending saved-plan load cannot overwrite a newer direct experiment choice", async () => {
  const h = harness();
  const pending = deferred();
  h.request((url) =>
    url.startsWith("/api/archive/plans/")
      ? pending.promise
      : Promise.resolve(report("newer")),
  );
  const load = h.api.loadPlan("old-plan");
  await h.api.selectExperiment("newer");
  pending.resolve({
    id: "old-plan",
    test_id: "older",
    status: "draft",
    payload: { alpha: 0.05, question: "old", baseline_uid: "fixture:1" },
  });
  await load;
  assert.equal(h.api.state.selected, "newer");
  assert.equal(h.api.state.plan, null);
});

test("a stale list response cannot trigger its default selection", async () => {
  const h = harness();
  const older = deferred(),
    newer = deferred();
  let call = 0;
  h.request((url) =>
    url.includes("/experiments?")
      ? ++call === 1
        ? older.promise
        : newer.promise
      : Promise.resolve(report("newer")),
  );
  const first = h.api.loadList(),
    second = h.api.loadList();
  newer.resolve({
    total: 1,
    items: [
      {
        id: "newer",
        headline: "new",
        arm_count: 2,
        impressions: 100,
        created_date: "2014-02-01",
        partition: "controlled",
      },
    ],
  });
  await second;
  await new Promise(setImmediate);
  older.resolve({
    total: 1,
    items: [
      {
        id: "older",
        headline: "old",
        arm_count: 2,
        impressions: 100,
        created_date: "2014-01-01",
        partition: "controlled",
      },
    ],
  });
  await first;
  assert.equal(h.api.state.selected, "newer");
});

test("a delayed save does not attach its plan to a newly selected experiment", async () => {
  const h = harness();
  h.api.state.selected = "older";
  h.api.state.report = report("older");
  h.get("baseline").value = "fixture:1";
  h.get("question").value = "question";
  const pending = deferred();
  h.request((url) =>
    url === "/api/archive/plans"
      ? pending.promise
      : Promise.resolve(report("newer")),
  );
  const save = h.api.savePlan({ preventDefault() {} });
  await h.api.selectExperiment("newer");
  pending.resolve({
    id: "older-plan",
    status: "draft",
    payload: { question: "question" },
  });
  await save;
  assert.equal(h.api.state.selected, "newer");
  assert.equal(h.api.state.plan, null);
});

test("unsaved options block freezing and send no request", async () => {
  const h = harness();
  h.api.state.selected = "test";
  h.get("baseline").value = "fixture:1";
  h.get("question").value = "changed";
  h.api.state.plan = {
    id: "plan",
    revision: 1,
    payload: {
      test_id: "test",
      baseline_uid: "fixture:1",
      alpha: 0.05,
      question: "saved",
    },
  };
  let calls = 0;
  h.request(() => {
    calls += 1;
  });
  await h.api.freezePlan();
  assert.equal(calls, 0);
  assert.match(h.get("notice").textContent, /Save your revised/);
});

test("undefined rates draw no marker and accessible bounds use human units", () => {
  const h = harness();
  const missing = h.api.chartLine([0, 0.1], null, null);
  assert.equal(missing.children.filter((n) => n.tag === "circle").length, 0);
  assert.match(missing.attributes["aria-label"], /undefined: no impressions/);
  const rate = h.api.chartLine([0, 0.1], [0.01, 0.03], 0.02);
  assert.match(rate.attributes["aria-label"], /2\.000%/);
  const difference = h.api.chartLine(
    [-0.1, 0.1],
    [-0.02, 0.04],
    0.01,
    false,
    [-0.01, 0.03],
  );
  assert.match(
    difference.attributes["aria-label"],
    /Bonferroni family interval/,
  );
  assert.match(difference.attributes["aria-label"], /\+1\.000 pp/);
  h.api.state.tab = "contrasts";
  h.api.state.report = {
    ...report("blocked"),
    eligible: false,
    alpha: 0.05,
    family_size: 1,
    allocation: { status: "unavailable" },
  };
  h.api.renderAnalysis();
  assert.match(
    h.get("method-note").textContent,
    /withheld by the source-quality rules/,
  );
  assert.doesNotMatch(
    h.get("method-note").textContent,
    /thin outer|thick inner/,
  );
});
