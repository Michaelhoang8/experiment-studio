const $ = (id) => document.getElementById(id);
const whole = (x) => Number(x).toLocaleString("en-CA");
const inHundred = (x) => (x * 100).toFixed(1);

async function request(url, body) {
  const response = await fetch(
    url,
    body && {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Workbench-Client": "browser",
      },
      body: JSON.stringify(body),
    },
  );
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "That didn’t work.");
  return data;
}

export function verdict({ comparison, difference }) {
  if (comparison.status === "insufficient_counts")
    return "Too few people to tell";
  if (comparison.status === "inconclusive") return "Could just be luck";
  return difference > 0 ? "Yes, it did better" : "No, it did worse";
}

function line(tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function show(items) {
  $("results").replaceChildren(
    ...items.map((item) => {
      const box = line(
        "article",
        "",
        item.comparison.status === "difference_detected"
          ? "result yes"
          : "result",
      );
      const [low, high] = item.comparison.difference_interval;
      const side = (x) => `${inHundred(Math.abs(x))} ${x < 0 ? "worse" : "better"}`;
      box.append(
        line("p", item.name, "name"),
        line("h2", verdict(item)),
        line(
          "p",
          `The old one got ${inHundred(item.a_rate)} yeses in 100 and the new one got ${inHundred(item.b_rate)}. The true gap is probably between ${side(low)} and ${side(high)}, in 100.`,
        ),
      );
      return box;
    }),
  );
}

async function attempt(work) {
  try {
    $("notice").textContent = "";
    await work();
  } catch (error) {
    $("notice").textContent = error.message;
  }
}

const refresh = async () => show((await request("/api/state")).experiments);

$("experiment-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const body = { name: form.get("name") };
  for (const key of ["a_visitors", "a_conversions", "b_visitors", "b_conversions"])
    body[key] = Number(form.get(key));
  attempt(async () => {
    await request("/api/experiments", body);
    await refresh();
  });
});

const plan = () =>
  attempt(async () => {
    const form = new FormData($("plan-form"));
    const { per_variant: each } = await request("/api/extensions/experiment-plan", {
      baseline: form.get("baseline") / 100,
      absolute_lift: form.get("lift") / 100,
    });
    $("plan").textContent = `${whole(each)} people for each one`;
  });
$("plan-form").addEventListener("submit", (event) => {
  event.preventDefault();
  plan();
});

plan();
attempt(refresh);
