const $ = (id) => document.getElementById(id),
  pct = (x) => Math.round(100 * x) + "%",
  pts = (e) => Math.max(1, Math.round(196 * e));

/* The opening scene: two seats side by side, one tipped back into the knees behind it. */
function rider(x, tilt, skin, shirt, cross) {
  return `<g transform="translate(${x} 0)"><g transform="rotate(${-tilt} 60 250)"><rect x="8" y="78" width="38" height="180" rx="16" fill="#4f8fc4"/><rect x="4" y="52" width="40" height="46" rx="14" fill="#ffcf1a"/><circle cx="74" cy="78" r="25" fill="${skin}"/><path d="M48 118q26-14 46 2l6 82H50z" fill="${shirt}"/></g><path d="M52 200h84v30H52z" fill="#8fb4d4"/><path d="M118 204h26v98h-26z" fill="#8fb4d4"/><path d="M112 298h48v14h-48z" fill="#fff"/><rect x="10" y="228" width="112" height="26" rx="10" fill="#4f8fc4"/><path d="M40 254h12v60H40zM100 254h12v60h-12z" fill="#7d95ab"/>${cross ? '<path d="M6 6l54 54M60 6L6 60" stroke="#d92b2b" stroke-width="15" stroke-linecap="round" transform="translate(116 34)"/>' : ""}</g>`;
}
$("scene").innerHTML = `<svg viewBox="0 26 420 290" role="img" aria-label="A passenger reclining into the knees of the person behind">${rider(10, 0, "#c98f62", "#ffffff", false)}${rider(206, 26, "#f0c39c", "#a9d8f2", true)}</svg>`;

/* ---------- 100 flyers ---------- */
let q = D.questions[0],
  how = "even";
const order = Array.from({ length: 100 }, (_, i) => i).sort((a, b) => Math.sin(a * 78.233 + 1) - Math.sin(b * 78.233 + 1)),
  SKIN = ["#f0c39c", "#c98f62", "#8a5a3a", "#e3ab7f"],
  seat = (i, rude) =>
    `<svg viewBox="0 0 40 50"><rect x="4" y="10" width="32" height="38" rx="8" fill="${rude ? "#d92b2b" : "#4f8fc4"}"/><circle cx="20" cy="14" r="9" fill="${SKIN[(i * 5) % 4]}"/><path d="M7 48V36q0-11 13-11t13 11v12z" fill="${rude ? "#8f1616" : "#152a55"}"/>${rude ? '<path d="M10 38l20 6M30 38l-20 6" stroke="#fff" stroke-width="4" stroke-linecap="round"/>' : '<path d="M14 40q6 5 12 0" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/>'}</svg>`;
function cabin() {
  const [p, e] = q[how],
    n = Math.round(100 * p),
    red = new Set(order.slice(0, n));
  $("cabin").innerHTML = Array.from({ length: 100 }, (_, i) => seat(i, red.has(i))).join("");
  $("pct").textContent = `${n}%`;
  $("raw").setAttribute("aria-pressed", how === "raw");
  $("even").setAttribute("aria-pressed", how === "even");
  const lo = Math.round(100 * p) - pts(e),
    hi = Math.round(100 * p) + pts(e);
  $("talk").textContent =
    how === "raw"
      ? `of the ${q.people} flyers who answered say yes. If they were a perfect slice of the country, the truth would be between ${lo}% and ${hi}%. They aren’t.`
      : `would say yes if these flyers matched the country’s mix of sex, age and schooling. The truth is probably between ${lo}% and ${hi}%.`;
}

/* ---------- who boarded ---------- */
const NAMES = { "> 60": "Over 60" },
  name = (s) => NAMES[s] ?? s;
$("mix").innerHTML = D.mix.map(([, level, got, want]) => `<div><span>${name(level)}</span><span role="img" aria-label="${pct(got)} answered, ${pct(want)} of adults"><i style="width:${(got / 0.5) * 88}%"></i><u style="left:${(want / 0.5) * 88}%"></u></span></div>`).join("");
$("cost").textContent = `${D.questions[0].people} answers become worth about ${D.questions[0].like}.`;

/* ---------- who disagrees ---------- */
$("tests").textContent = `Across nine questions there are ${D.tests} ways to split people up. Check them one at a time and ${D.tempting} look like real differences. With that many tries, luck alone would hand you about ${Math.round(D.tests / 20)}. After allowing for that, ${D.real} hold up.`;
const TRAITS = { Gender: "Sex", Reclines: "How often they recline", Height: "Height", Age: "Age", Schooling: "Schooling", "Children at home": "Children at home" };
function who() {
  $("who").innerHTML = Object.entries(TRAITS)
    .map(([k, n]) => {
      const lines = q.groups
        .filter((g) => g[0] === k)
        .map(([, level, people, p, e, real]) => {
          const lo = Math.max(0, 100 * p - pts(e)),
            hi = Math.min(100, 100 * p + pts(e));
          return `<div class="line${real ? " real" : ""}"><span>${name(level)}</span><span class="t" title="${people} people"><s style="left:${lo}%;width:${hi - lo}%"></s><em style="left:${100 * p}%"></em></span><output>${pct(p)}</output></div>`;
        });
      return `<div><h3>${n}</h3>${lines.join("")}</div>`;
    })
    .join("");
}
$("save").onclick = () => {
  const cell = (v) => `"${String(v).replace(/"/g, '""')}"`,
    out = [["Is it rude to...", "Split by", "Group", "People", "Says rude (%)", "Margin (points)", "Really different"]];
  for (const k of D.questions) {
    out.push([k.label, "Everyone", "Everyone", k.people, (100 * k.even[0]).toFixed(1), (196 * k.even[1]).toFixed(1), ""]);
    for (const [t, l, n, p, e, r] of k.groups) out.push([k.label, TRAITS[t], name(l), n, (100 * p).toFixed(1), (196 * e).toFixed(1), r > 0 ? "higher" : r < 0 ? "lower" : "no"]);
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + out.map((r) => r.map(cell).join(",")).join("\r\n")], { type: "text/csv" }));
  a.download = "plane-manners.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

/* ---------- how many ---------- */
function many() {
  const n = Math.round(50 * 1.17 ** +$("n").value),
    people = +n.toPrecision(2),
    plain = 98 / Math.sqrt(people),
    real = plain * Math.sqrt(D.questions[0].people / D.questions[0].like);
  $("nv").textContent = people.toLocaleString("en-CA");
  $("n").setAttribute("aria-valuetext", `${people} people`);
  $("mv").textContent = `±${plain < 9.95 ? plain.toFixed(1) : Math.round(plain)}`;
  $("mt").textContent = `points, if they’re a fair slice of the country. With passengers as lopsided as these, it’s more like ±${real < 9.95 ? real.toFixed(1) : Math.round(real)}.`;
}
$("n").oninput = many;

$("ask").innerHTML = D.questions.map((k) => `<option value="${k.key}">${k.label.toLowerCase()}?</option>`).join("");
$("ask").onchange = (e) => {
  q = D.questions.find((k) => k.key === e.target.value);
  cabin();
  who();
};
$("raw").onclick = () => ((how = "raw"), cabin());
$("even").onclick = () => ((how = "even"), cabin());
cabin();
who();
many();
