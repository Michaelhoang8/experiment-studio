const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("en-CA");
const pct = (value, digits = 2) =>
  value === null ? "—" : `${(value * 100).toFixed(digits)}%`;
const pp = (value) => `${value > 0 ? "+" : ""}${(value * 100).toFixed(2)} in 100`;
const reasons = {
  publisher_notice_window: "May not have been fair",
  fewer_than_two_arms: "Only one headline",
  zero_impressions: "A headline was never shown",
  missing_headline: "No headline on record",
  missing_image_identifier: "No picture on record",
};
const state = {
  month: "",
  offset: 0,
  listRevision: 0,
  planListRevision: 0,
  detailRevision: 0,
  selected: null,
  report: null,
  tab: "rates",
  summary: null,
  plan: null,
  createRequest: null,
  busy: false,
};

const day = (date) =>
  new Date(`${date}T12:00:00`).toLocaleDateString("en-CA", {
    month: "long",
    day: "numeric",
    year: "numeric",
  });

// Says in words whether any headline beat the one it was compared with.
function verdict(report) {
  if (!report.eligible) return "No winner for this one";
  const sure = report.comparisons.filter((c) => c.holm_p <= report.alpha);
  if (!sure.length) return "Too close to call";
  const letter = (uid) =>
    String.fromCharCode(65 + report.arms.findIndex((a) => a.uid === uid));
  const best = sure.reduce((a, b) => (b.difference > a.difference ? b : a));
  return best.difference > 0
    ? `${letter(best.uid)} beat ${letter(report.baseline_uid)}`
    : `Nothing beat ${letter(report.baseline_uid)}`;
}

function node(tag, className = "", text = "") {
  const result = document.createElement(tag);
  result.className = className;
  result.textContent = text;
  return result;
}

function svg(tag, attributes) {
  const result = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes))
    result.setAttribute(key, String(value));
  return result;
}

function message(text = "") {
  $("notice").textContent = text;
  $("drawer-notice").textContent = $("options").open ? text : "";
}

async function request(url, body) {
  const response = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Workbench-Client": "browser",
          },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok)
    throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function disableLink(id) {
  const link = $(id);
  link.removeAttribute("href");
  link.classList.add("disabled");
  link.setAttribute("aria-disabled", "true");
}

function enableLink(id, url) {
  const link = $(id);
  link.href = url;
  link.classList.remove("disabled");
  link.setAttribute("aria-disabled", "false");
}

function invalidateDetail() {
  state.detailRevision += 1;
  state.report = null;
  disableLink("export");
  $("save-plan").disabled = true;
  $("forest").replaceChildren(node("div", "empty", "Loading…"));
  $("source-records").replaceChildren();
  $("analysis-detail").replaceChildren();
  $("exclusion").hidden = true;
  return state.detailRevision;
}

function resetPlan() {
  state.plan = null;
  state.createRequest = null;
  $("baseline").disabled = false;
  $("alpha").disabled = false;
  $("question").disabled = false;
  renderPlan();
}

function renderOverview() {
  const s = state.summary;
  $("archive-total").textContent =
    `${number.format(s.totals.experiments)} tests, ${number.format(s.totals.arms)} headlines, shown ${number.format(s.totals.impressions)} times`;
  const maximum = Math.max(...s.months.map((m) => m.experiments));
  const ruler = $("month-ruler");
  ruler.replaceChildren();
  for (const month of s.months) {
    const button = node("button");
    button.title = `${month.month}: ${number.format(month.experiments)} tests, ${number.format(month.flagged)} of them maybe unfair`;
    button.setAttribute("aria-label", button.title);
    button.setAttribute("aria-pressed", String(state.month === month.month));
    button.classList.toggle("active", state.month === month.month);
    const bar = node("span", "bar");
    bar.style.height = `${(month.experiments / maximum) * 100}%`;
    button.append(bar);
    if (month.flagged) {
      const risk = node("span", "bar risk-bar");
      risk.style.height = `${(month.flagged / maximum) * 100}%`;
      button.append(risk);
    }
    button.addEventListener("click", () => {
      state.month = month.month;
      state.offset = 0;
      renderOverview();
      loadList();
    });
    ruler.append(button);
  }
  $("all-months").textContent = state.month || "All months";
  const quality = $("quality-content");
  quality.replaceChildren(
    node(
      "p",
      "quality-intro",
      `${number.format(s.totals.eligible)} tests count. ${number.format(s.totals.notice_flagged)} may not have been fair.`,
    ),
  );
  const table = node("table", "quality-table");
  const head = node("tr");
  head.append(
    node("th", "", "Why"),
    node("th", "", "Tests"),
  );
  table.append(head);
  for (const group of s.quality) {
    const keys = JSON.parse(group.blockers);
    const row = node("tr");
    row.append(
      node(
        "td",
        "",
        keys.length
          ? keys.map((key) => reasons[key] || key).join(" + ")
          : "Counts",
      ),
      node("td", "", number.format(group.experiments)),
    );
    table.append(row);
  }
  quality.append(
    table,
    node(
      "p",
      "quality-limit",
      "Tests that were left out are still here to look at. They just don’t get a winner.",
    ),
  );
}

async function loadList() {
  message();
  const revision = ++state.listRevision;
  invalidateDetail();
  state.selected = null;
  resetPlan();
  $("selected-title").textContent = "Which one won?";
  $("selected-meta").textContent = "Loading";
  $("experiment-list").replaceChildren(node("div", "empty", "Loading…"));
  const q = new URLSearchParams({
    q: $("search").value,
    partition: $("partition").value,
    quality: $("quality").value,
    month: state.month,
    offset: String(state.offset),
  });
  try {
    const result = await request(`/api/archive/experiments?${q}`);
    if (revision !== state.listRevision) return;
    $("list-count").textContent = `${number.format(result.total)} tests`;
    $("page-number").textContent = result.total
      ? `${state.offset + 1}–${Math.min(state.offset + 40, result.total)}`
      : "0";
    $("previous").disabled = state.offset === 0;
    $("next").disabled = state.offset + 40 >= result.total;
    const list = $("experiment-list");
    list.replaceChildren();
    for (const item of result.items) {
      const button = node("button", "experiment-item");
      button.dataset.id = item.id;
      button.append(
        node("span", "date", `${day(item.created_date)}`),
        node("span", "title", item.headline || "No headline on record"),
        node(
          "span",
          "meta",
          `${item.arm_count} headlines, shown ${number.format(item.impressions)} times`,
        ),
      );
      button.addEventListener("click", () => selectExperiment(item.id));
      list.append(button);
    }
    if (result.items.length) selectExperiment(result.items[0].id);
    else {
      $("selected-meta").textContent = "Nothing found";
      $("forest").replaceChildren(
        node("div", "empty", "No tests match. Try another word or month."),
      );
      list.append(node("div", "empty", "Nothing found"));
    }
  } catch (error) {
    if (revision === state.listRevision) message(error.message);
  }
}

async function selectExperiment(id, settings = null) {
  message();
  state.selected = id;
  if (!settings) {
    resetPlan();
    $("alpha").value = "0.05";
  }
  for (const button of $("experiment-list").children)
    button.classList.toggle("selected", button.dataset.id === id);
  await loadDetail(settings?.baseline_uid);
}

async function loadDetail(baseline) {
  const revision = invalidateDetail();
  const id = state.selected;
  if (!id) return;
  const alpha = $("alpha").value;
  const q = new URLSearchParams({ alpha });
  if (baseline) q.set("baseline", baseline);
  try {
    const report = await request(`/api/archive/experiments/${id}?${q}`);
    if (revision !== state.detailRevision || state.selected !== id) return;
    state.report = report;
    $("baseline").replaceChildren();
    report.arms.forEach((arm, index) => {
      const option = node(
        "option",
        "",
        `${String.fromCharCode(65 + index)} ${(arm.headline || "No headline on record").slice(0, 60)}`,
      );
      option.value = arm.uid;
      $("baseline").append(option);
    });
    $("baseline").value = report.baseline_uid;
    $("selected-meta").textContent =
      `${day(report.experiment.created_date)}, ${report.arms.length} headlines`;
    $("selected-title").textContent = verdict(report);
    enableLink("export", `/api/archive/experiments/${id}/export?${q}`);
    $("save-plan").disabled =
      !report.eligible || state.plan?.status === "frozen";
    $("exclusion").hidden = report.eligible;
    $("exclusion").textContent =
      `No winner here: ${report.blockers.map((key) => reasons[key] || key).join("; ")}. The raw counts are still shown.`;
    renderAnalysis();
    renderPlan();
  } catch (error) {
    if (revision === state.detailRevision) message(error.message);
  }
}

function chartLine(domain, interval, estimate, baseline = false, inner = null) {
  const label =
    estimate === null
      ? "Never shown, so there is no rate to draw."
      : inner
        ? `Gap ${pp(estimate)}. Range on its own ${pp(inner[0])} to ${pp(inner[1])}. Range allowing for every comparison ${pp(interval[0])} to ${pp(interval[1])}.`
        : interval
          ? `Clicked: ${pct(estimate, 3)}. Range ${pct(interval[0], 3)} to ${pct(interval[1], 3)}.`
          : `${pct(estimate, 3)} clicked. No range shown.`;
  const drawing = svg("svg", {
    viewBox: "0 0 500 42",
    preserveAspectRatio: "none",
    class: "interval-svg",
    role: "img",
    "aria-label": label,
  });
  const scale = (x) => 8 + ((x - domain[0]) / (domain[1] - domain[0])) * 484;
  for (let i = 0; i <= 4; i += 1)
    drawing.append(
      svg("line", {
        x1: 8 + i * 121,
        x2: 8 + i * 121,
        y1: 0,
        y2: 42,
        stroke: "#c4c4c4",
        "stroke-dasharray": "2 4",
      }),
    );
  if (domain[0] < 0)
    drawing.append(
      svg("line", {
        x1: scale(0),
        x2: scale(0),
        y1: 0,
        y2: 42,
        stroke: "#525252",
      }),
    );
  if (interval) {
    drawing.append(
      svg("line", {
        x1: scale(interval[0]),
        x2: scale(interval[1]),
        y1: 20,
        y2: 20,
        stroke: inner ? "#8a8a8a" : "#141414",
        "stroke-width": inner ? 3 : 4,
      }),
    );
    for (const point of interval)
      drawing.append(
        svg("line", {
          x1: scale(point),
          x2: scale(point),
          y1: 13,
          y2: 27,
          stroke: "#141414",
          "stroke-width": 1.5,
        }),
      );
  }
  if (inner)
    drawing.append(
      svg("line", {
        x1: scale(inner[0]),
        x2: scale(inner[1]),
        y1: 20,
        y2: 20,
        stroke: "#141414",
        "stroke-width": 6,
      }),
    );
  if (estimate !== null)
    drawing.append(
      svg("circle", {
        cx: scale(estimate),
        cy: 20,
        r: baseline ? 5 : 6,
        fill: baseline ? "#ffffff" : "#e2001a",
        stroke: "#e2001a",
        "stroke-width": 2,
      }),
    );
  return drawing;
}

function renderAxis(domain, contrasts) {
  const row = node("div", "forest-axis");
  row.append(node("span", "axis-label", "Headline"));
  const drawing = svg("svg", {
    viewBox: "0 0 500 32",
    preserveAspectRatio: "none",
    class: "axis-svg",
    "aria-hidden": true,
  });
  for (let i = 0; i <= 4; i += 1) {
    const x = 8 + i * 121;
    const value = domain[0] + (i / 4) * (domain[1] - domain[0]);
    const text = svg("text", {
      x,
      y: 18,
      fill: "#525252",
      "font-size": 14,
      "font-family": "Asap",
      "text-anchor": i === 0 ? "start" : i === 4 ? "end" : "middle",
    });
    text.textContent = contrasts
      ? `${(value * 100).toFixed(2)}`
      : pct(value, 1);
    drawing.append(text);
  }
  row.append(drawing);
  return row;
}

function renderAnalysis() {
  const report = state.report;
  if (!report) return;
  const contrasts = state.tab === "contrasts";
  const sources = state.tab === "source";
  for (const tab of ["rates", "contrasts", "source"]) {
    $(`${tab}-tab`).classList.toggle("active", state.tab === tab);
    $(`${tab}-tab`).setAttribute("aria-selected", String(state.tab === tab));
  }
  $("forest").hidden = sources;
  $("source-records").hidden = !sources;
  $("plot-caption").textContent = sources
    ? `Record ${report.experiment.id}`
    : contrasts
      ? "Difference in clicks per 100 times shown"
      : "Clicks out of times shown";
  const confidence = Math.round((1 - report.alpha) * 100);
  $("confidence-label").textContent = sources
    ? "Exactly as published"
    : !report.eligible
      ? "Counts only"
      : contrasts
        ? `Thick line: ${confidence}% range. Thin line: allowing for every comparison`
        : `The line is the ${confidence}% range`;
  if (sources) renderSource();
  else {
    const forest = $("forest");
    forest.replaceChildren();
    if (contrasts && !report.eligible)
      forest.append(
        node("div", "empty", "This test doesn’t get a winner."),
      );
    else {
      const maximum = contrasts
        ? Math.max(
            0.0001,
            ...report.comparisons.flatMap((c) =>
              c.family_interval.map(Math.abs),
            ),
          ) * 1.15
        : Math.max(
            0.001,
            ...report.arms.map((a) => a.rate_interval?.[1] ?? a.rate ?? 0),
          ) * 1.15;
      const domain = contrasts
        ? [-maximum, maximum]
        : [0, Math.min(1, maximum)];
      forest.append(renderAxis(domain, contrasts));
      const pictures = new Map(
        [...new Set(report.arms.map((a) => a.image_id).filter(Boolean))].map(
          (image, i) => [image, i + 1],
        ),
      );
      report.arms.forEach((arm, index) => {
        const comparison = report.comparisons.find((c) => c.uid === arm.uid);
        if (contrasts && !comparison) return;
        const baseline = arm.uid === report.baseline_uid;
        const row = node("div", "forest-row");
        const heading = node("div", "arm-heading");
        heading.append(
          node("span", "arm-letter", String.fromCharCode(65 + index)),
        );
        const label = node("div");
        label.append(
          node("p", "arm-label", arm.headline || "No headline on record"),
        );
        label.append(
          node(
            "div",
            "arm-sub",
            `${baseline ? "The others are compared with this one. " : ""}Picture ${pictures.get(arm.image_id) || "missing"}`,
          ),
        );
        heading.append(label);
        const plot = node("div", "arm-plot");
        plot.append(
          chartLine(
            domain,
            contrasts ? comparison.family_interval : arm.rate_interval,
            contrasts ? comparison.difference : arm.rate,
            baseline,
            contrasts ? comparison.interval : null,
          ),
        );
        const values = node("div", "arm-values");
        values.append(
          node(
            "strong",
            contrasts
              ? comparison.difference >= 0
                ? "positive"
                : "negative"
              : "",
            contrasts ? pp(comparison.difference) : pct(arm.rate),
          ),
        );
        const p = contrasts
          ? comparison.holm_p <= report.alpha ? "a real difference" : "could be luck"
          : `${number.format(arm.clicks)} of ${number.format(arm.impressions)}`;
        values.append(node("span", "", p));
        plot.append(values);
        row.append(heading, plot);
        forest.append(row);
      });
    }
  }
  const details = $("analysis-detail");
  details.replaceChildren();
  const family = node("div");
  family.append(
    node("b", "", `${report.family_size} ${report.family_size === 1 ? "comparison" : "comparisons"} made at once`),
    node(
      "div",
      "",
      "The more you compare, the bigger a gap has to be to count.",
    ),
  );
  const allocation = node("div");
  allocation.append(
    node(
      "b",
      "",
      report.allocation.status === "calculated"
        ? report.allocation.p_value < 0.001 ? "Readers were not shared out evenly" : "Readers were shared out evenly"
        : "Too few readers to check the split",
    ),
    node(
      "div",
      "",
      "An uneven split can mean the test itself was broken.",
    ),
  );
  details.append(family, allocation);
  $("method-note").textContent = !report.eligible
    ? "This test was left out, so its counts are shown without a winner."
    : `Nobody recorded when or why each test was stopped. ${contrasts ? "The verdict uses Holm’s correction and the thin line uses Bonferroni’s, so now and then they disagree." : "If the picture changed too, the headline may not deserve the credit."}`;
}

function formatP(value) {
  return value < 0.0001 ? "< 0.0001" : value.toFixed(4);
}

function renderSource() {
  const container = $("source-records");
  container.replaceChildren(
    node(
      "p",
      "source-caption",
      "“Winner” is the one an editor picked. The “significance” column is the site’s own score, not a chance of luck.",
    ),
  );
  state.report.arms.forEach((arm, index) => {
    const details = node("details", "source-arm");
    details.append(
      node(
        "summary",
        "",
        `${String.fromCharCode(65 + index)}. ${arm.headline || "No headline on record"}`,
      ),
    );
    const table = node("table", "source-table");
    for (const [key, value] of Object.entries(arm.source_fields)) {
      const row = node("tr");
      row.append(
        node("th", "", key || "row"),
        node("td", "", value || "(empty)"),
      );
      table.append(row);
    }
    details.append(table);
    container.append(details);
  });
}

function currentSpecification() {
  return {
    test_id: state.selected,
    baseline_uid: $("baseline").value,
    alpha: Number($("alpha").value),
    question: $("question").value,
  };
}

function renderPlan() {
  const plan = state.plan;
  $("plan-history").replaceChildren();
  disableLink("plan-export");
  $("freeze-plan").disabled = !plan || plan.status !== "draft" || state.busy;
  $("save-plan").disabled =
    !state.report?.eligible || plan?.status === "frozen" || state.busy;
  $("save-plan").textContent = plan
    ? "Save changes"
    : "Save";
  $("plan-status").textContent = plan
    ? `${plan.status === "frozen" ? "Locked" : "Saved"}, version ${plan.revision}`
    : "Not saved";
  $("plan-info").textContent = plan
    ? plan.status === "frozen" ? "This version can’t be changed any more." : "Lock it when you’re done, so it can’t be changed later."
    : "Each save keeps the numbers it was made from. Locking one stops it being changed later.";
  if (plan) {
    for (const event of plan.history)
      $("plan-history").append(
        node(
          "li",
          "",
          `Version ${event.revision}, ${{ created: "saved", create: "saved", revise: "changed", revised: "changed", freeze: "locked", frozen: "locked" }[event.action] || event.action} ${event.at.slice(0, 16).replace("T", " ")} UTC`,
        ),
      );
    if (plan.status === "frozen")
      enableLink("plan-export", `/api/archive/plans/${plan.id}/export`);
  }
  for (const id of ["baseline", "alpha", "question"])
    $(id).disabled = plan?.status === "frozen" || state.busy;
}

async function savedPlans() {
  const revision = ++state.planListRevision;
  try {
    const data = await request("/api/archive/plans");
    if (revision !== state.planListRevision) return;
    $("saved-plans").replaceChildren();
    for (const plan of data.items) {
      const button = node(
        "button",
        "saved-plan",
        `${plan.status === "frozen" ? "Locked" : "Saved"}, version ${plan.revision}: ${plan.question}`,
      );
      button.addEventListener("click", () => loadPlan(plan.id));
      $("saved-plans").append(button);
    }
    if (!data.items.length)
      $("saved-plans").append(node("p", "", "Nothing saved yet."));
  } catch (error) {
    message(error.message);
  }
}

async function loadPlan(id) {
  if (state.busy) return;
  state.busy = true;
  const revision = ++state.listRevision;
  const detailRevision = invalidateDetail();
  renderPlan();
  try {
    const plan = await request(`/api/archive/plans/${id}`);
    if (
      revision !== state.listRevision ||
      detailRevision !== state.detailRevision
    )
      return;
    state.plan = plan;
    state.createRequest = null;
    $("alpha").value = String(plan.payload.alpha);
    $("question").value = plan.payload.question;
    await selectExperiment(plan.test_id, plan.payload);
  } catch (error) {
    message(error.message);
  } finally {
    state.busy = false;
    renderPlan();
  }
}

async function savePlan(event) {
  event.preventDefault();
  if (!state.report?.eligible || state.busy) return;
  const specification = currentSpecification();
  const selected = state.selected;
  const revision = state.detailRevision;
  state.busy = true;
  renderPlan();
  try {
    let plan;
    if (state.plan)
      plan = await request(`/api/archive/plans/${state.plan.id}`, {
        revision: state.plan.revision,
        action: "revise",
        specification,
      });
    else {
      state.createRequest ??= { id: crypto.randomUUID(), specification };
      plan = await request("/api/archive/plans", state.createRequest);
    }
    if (state.selected === selected && state.detailRevision === revision) {
      state.plan = plan;
      $("question").value = plan.payload.question;
    }
    await savedPlans();
    message("Saved.");
  } catch (error) {
    message(error.message);
  } finally {
    state.busy = false;
    renderPlan();
  }
}

async function freezePlan() {
  if (!state.plan || state.busy) return;
  // Unsaved edits must never be silently omitted from the frozen specification.
  const current = currentSpecification();
  if (
    Object.keys(current).some((key) => current[key] !== state.plan.payload[key])
  ) {
    message("Save your changes before locking.");
    return;
  }
  const id = state.plan.id;
  state.busy = true;
  renderPlan();
  try {
    const plan = await request(`/api/archive/plans/${id}`, {
      revision: state.plan.revision,
      action: "freeze",
    });
    if (state.plan?.id === id) state.plan = plan;
    await savedPlans();
    message("Locked. You can download it now.");
  } catch (error) {
    message(error.message);
  } finally {
    state.busy = false;
    renderPlan();
  }
}

let searchTimer;
$("search").addEventListener("input", () => {
  state.listRevision += 1;
  invalidateDetail();
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.offset = 0;
    loadList();
  }, 200);
});
for (const id of ["partition", "quality"])
  $(id).addEventListener("change", () => {
    state.offset = 0;
    loadList();
  });
$("all-months").addEventListener("click", () => {
  state.month = "";
  state.offset = 0;
  renderOverview();
  loadList();
});
$("previous").addEventListener("click", () => {
  state.offset = Math.max(0, state.offset - 40);
  loadList();
});
$("next").addEventListener("click", () => {
  state.offset += 40;
  loadList();
});
for (const tab of ["rates", "contrasts", "source"])
  $(`${tab}-tab`).addEventListener("click", () => {
    state.tab = tab;
    renderAnalysis();
  });
for (const id of ["baseline", "alpha"])
  $(id).addEventListener("change", () => {
    state.createRequest = null;
    loadDetail($("baseline").value);
  });
$("question").addEventListener("input", () => {
  state.createRequest = null;
});
$("analysis-form").addEventListener("submit", savePlan);
$("freeze-plan").addEventListener("click", freezePlan);
$("new-plan").addEventListener("click", () => {
  if (!state.busy) resetPlan();
});
$("options-open").addEventListener("click", () => {
  document.body.classList.add("modal-open");
  $("options").showModal();
  savedPlans();
});
$("quality-open").addEventListener("click", () => {
  document.body.classList.add("modal-open");
  $("quality-dialog").showModal();
});
for (const dialog of document.querySelectorAll("dialog"))
  dialog.addEventListener("close", () =>
    document.body.classList.remove("modal-open"),
  );
for (const button of document.querySelectorAll("[data-close]"))
  button.addEventListener("click", () => $(button.dataset.close).close());

async function start() {
  try {
    state.summary = await request("/api/archive");
    renderOverview();
    await loadList();
  } catch (error) {
    message(error.message);
  }
}
start();
