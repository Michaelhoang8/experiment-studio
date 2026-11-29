const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("en-CA");
const pct = (value, digits = 2) =>
  value === null ? "—" : `${(value * 100).toFixed(digits)}%`;
const pp = (value) => `${value > 0 ? "+" : ""}${(value * 100).toFixed(3)} pp`;
const reasons = {
  publisher_notice_window: "Publisher randomization warning window",
  fewer_than_two_arms: "Fewer than two packages",
  zero_impressions: "A package has no impressions",
  missing_headline: "Missing headline",
  missing_image_identifier: "Missing image identifier",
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
            "X-Portfolio-Client": "browser",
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
  $("forest").replaceChildren(node("div", "empty", "Loading source counts…"));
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
    `${number.format(s.totals.experiments)} experiments · ${number.format(s.totals.arms)} packages · ${number.format(s.totals.impressions)} impressions`;
  const maximum = Math.max(...s.months.map((m) => m.experiments));
  const ruler = $("month-ruler");
  ruler.replaceChildren();
  for (const month of s.months) {
    const button = node("button");
    button.title = `${month.month}: ${number.format(month.experiments)} experiments; ${number.format(month.flagged)} flagged by notice`;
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
      `${number.format(s.totals.eligible)} experiments pass the project’s source-quality rules. ${number.format(s.totals.notice_flagged)} fall inside the publisher’s warning window.`,
    ),
  );
  const table = node("table", "quality-table");
  const head = node("tr");
  head.append(
    node("th", "", "Source quality group"),
    node("th", "", "Experiments"),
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
          : "Eligible under the project rules",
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
      "Missing package identifiers are retained but excluded from inference. Eligibility does not establish valid original randomization, independent people or fixed-horizon stopping.",
    ),
  );
}

async function loadList() {
  message();
  const revision = ++state.listRevision;
  invalidateDetail();
  state.selected = null;
  resetPlan();
  $("selected-title").textContent = "Package comparison";
  $("selected-meta").textContent = "LOADING ARCHIVE";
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
    $("list-count").textContent = `${number.format(result.total)} experiments`;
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
        node("span", "date", `${item.created_date} · ${item.partition}`),
        node("span", "title", item.headline || "Missing source headline"),
        node(
          "span",
          "meta",
          `${item.arm_count} packages · ${number.format(item.impressions)} impressions`,
        ),
      );
      button.addEventListener("click", () => selectExperiment(item.id));
      list.append(button);
    }
    if (result.items.length) selectExperiment(result.items[0].id);
    else {
      $("selected-meta").textContent = "NO MATCHES";
      $("forest").replaceChildren(
        node("div", "empty", "No experiments match these filters."),
      );
      list.append(node("div", "empty", "No matches"));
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
        `${String.fromCharCode(65 + index)} · source row ${arm.ordinal}`,
      );
      option.value = arm.uid;
      $("baseline").append(option);
    });
    $("baseline").value = report.baseline_uid;
    $("selected-meta").textContent =
      `${report.experiment.created_date} · ${report.experiment.partition.toUpperCase()} · ${report.arms.length} PACKAGES`;
    $("selected-title").textContent = `Experiment ${id.slice(-8)}`;
    enableLink("export", `/api/archive/experiments/${id}/export?${q}`);
    $("save-plan").disabled =
      !report.eligible || state.plan?.status === "frozen";
    $("exclusion").hidden = report.eligible;
    $("exclusion").textContent =
      `Outcome comparisons withheld: ${report.blockers.map((key) => reasons[key] || key).join("; ")}. Raw package counts remain available.`;
    renderAnalysis();
    renderPlan();
  } catch (error) {
    if (revision === state.detailRevision) message(error.message);
  }
}

function chartLine(domain, interval, estimate, baseline = false, inner = null) {
  const label =
    estimate === null
      ? "Rate undefined: no impressions. No rate marker or interval is drawn."
      : inner
        ? `Rate difference ${pp(estimate)}. Pointwise Newcombe interval ${pp(inner[0])} to ${pp(inner[1])}. Bonferroni family interval ${pp(interval[0])} to ${pp(interval[1])}.`
        : interval
          ? `Observed rate ${pct(estimate, 3)}. Pointwise Wilson interval ${pct(interval[0], 3)} to ${pct(interval[1], 3)}.`
          : `Observed rate ${pct(estimate, 3)}. Intervals withheld.`;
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
        stroke: "#51353c",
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
        stroke: "#b69b9e",
      }),
    );
  if (interval) {
    drawing.append(
      svg("line", {
        x1: scale(interval[0]),
        x2: scale(interval[1]),
        y1: 20,
        y2: 20,
        stroke: inner ? "#9e727e" : "#ffa082",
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
          stroke: "#c98092",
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
        stroke: "#ffa082",
        "stroke-width": 5,
      }),
    );
  if (estimate !== null)
    drawing.append(
      svg("circle", {
        cx: scale(estimate),
        cy: 20,
        r: baseline ? 5 : 6,
        fill: baseline ? "#1c1015" : "#ffa082",
        stroke: "#ffa082",
        "stroke-width": 2,
      }),
    );
  return drawing;
}

function renderAxis(domain, contrasts) {
  const row = node("div", "forest-axis");
  row.append(node("span", "axis-label", "HEADLINE + IMAGE PACKAGE"));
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
      fill: "#b69b9e",
      "font-size": 12,
      "font-family": "Sora",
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
    ? `Source ID ${report.experiment.id}`
    : contrasts
      ? "Absolute rate difference · percentage points"
      : "Clicks / impressions";
  const confidence = Math.round((1 - report.alpha) * 100);
  $("confidence-label").textContent = sources
    ? "Original fields, unchanged values"
    : !report.eligible
      ? "Descriptive counts only"
      : contrasts
        ? `${confidence}% pointwise + Bonferroni family intervals`
        : `${confidence}% pointwise Wilson intervals`;
  if (sources) renderSource();
  else {
    const forest = $("forest");
    forest.replaceChildren();
    if (contrasts && !report.eligible)
      forest.append(
        node("div", "empty", "Comparisons are withheld for this experiment."),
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
          node("p", "arm-label", arm.headline || "Missing source headline"),
        );
        label.append(
          node(
            "div",
            "arm-sub",
            `${baseline ? "COMPARATOR · " : ""}Row ${number.format(arm.ordinal)} · Image ${arm.image_id ? arm.image_id.slice(-8) : "unavailable"}`,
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
          ? `Holm p = ${formatP(comparison.holm_p)}`
          : `${number.format(arm.clicks)} / ${number.format(arm.impressions)}`;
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
    node("b", "", `${report.family_size} contrasts in this family`),
    node(
      "div",
      "",
      "Default comparator: first source row, not the editor’s selected package.",
    ),
  );
  const allocation = node("div");
  allocation.append(
    node(
      "b",
      "",
      report.allocation.status === "calculated"
        ? `Equal-allocation diagnostic · p ${formatP(report.allocation.p_value)}`
        : "Equal-allocation diagnostic unavailable",
    ),
    node(
      "div",
      "",
      "Assumes equal independent allocations. This is not a randomization verdict.",
    ),
  );
  details.append(family, allocation);
  $("method-note").textContent = !report.eligible
    ? "Outcome comparisons and intervals are withheld by the source-quality rules. Original counts remain available for inspection. The equal-allocation diagnostic is conditional and does not validate randomization."
    : `${report.caveat} ${contrasts ? "The thin outer interval uses Bonferroni; the thick inner interval is pointwise. Holm decisions and Bonferroni intervals are different procedures." : "A package can change both headline and image. Its rate difference is not a headline-only effect."}`;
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
      `Input SHA-256: ${state.report.input_sha256}. “Winner” is the editor’s selection; the publisher’s “significance” column is not a statistical p-value.`,
    ),
  );
  state.report.arms.forEach((arm, index) => {
    const details = node("details", "source-arm");
    details.append(
      node(
        "summary",
        "",
        `Package ${String.fromCharCode(65 + index)} · ${arm.partition} · source row ${arm.ordinal}`,
      ),
    );
    const table = node("table", "source-table");
    for (const [key, value] of Object.entries(arm.source_fields)) {
      const row = node("tr");
      row.append(
        node("th", "", key || "publisher row index"),
        node("td", "", value || "(empty source field)"),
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
    ? "Save revised specification"
    : "Save specification";
  $("plan-status").textContent = plan
    ? `${plan.status.toUpperCase()} · VERSION ${plan.revision}`
    : "UNSAVED RETROSPECTIVE SPECIFICATION";
  $("plan-info").textContent = plan
    ? `${plan.id} · Source ${plan.payload.input_sha256.slice(0, 16)}. Retrospective specification, not preregistration.`
    : "Saving is not preregistration. Source counts and the entire contrast family are bound to each version.";
  if (plan) {
    for (const event of plan.history)
      $("plan-history").append(
        node(
          "li",
          "",
          `Version ${event.revision} · ${event.action} · ${event.at.slice(0, 19).replace("T", " ")} UTC`,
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
        `${plan.status} · version ${plan.revision} · ${plan.id}`,
      );
      button.addEventListener("click", () => loadPlan(plan.id));
      $("saved-plans").append(button);
    }
    if (!data.items.length)
      $("saved-plans").append(node("p", "", "No saved specifications."));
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
    message("Retrospective specification saved.");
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
    message("Save your revised options before freezing.");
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
    message("Version frozen. Its source-bound analysis can now be exported.");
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
