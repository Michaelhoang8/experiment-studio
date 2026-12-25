# Experiment Studio

Three tools for telling a real difference from ordinary luck. One reads a survey about manners on planes. One watches a production line and decides when to stop it. One reads 32,487 headline tests from a news site.

## Is it rude to recline?

<p align="center"><img src="docs/screenshots/survey.webp" alt="An airline safety card. One hundred seated flyers turn red as they call something rude, and a chart shows men and women disagreeing about babies on planes" width="100%"></p>

In 2014 a news site reported that 41% of flyers think reclining your seat is rude. This project takes the same 1,040 answers and shows how much weight they can carry.

**Download the repo and open [`survey/index.html`](survey/index.html) in a browser.** Nothing to install.

- **The wrong people answered.** Only 11% had stopped at high school, against 42% of adults. Matching the sample to the country moves the answer to **44%**, give or take 5.
- **Matching has a price.** 837 answers end up worth about **385**.
- **Most “differences” are luck.** Split nine questions by age, sex, schooling and so on, and 26 of 144 comparisons look real. After allowing for that many tries, **5** do.
- **What’s left is worth knowing.** 44% of men call it rude to bring a baby on a plane. 18% of women do. And 75% of people who never recline say reclining is rude, against 19% of those who usually do.

Every table can be downloaded as a spreadsheet, with margins and a note on which differences hold up.

<details>
<summary>How it works, and its limits</summary>

- [`survey/tabulate.py`](survey/tabulate.py) weights people by raking to national figures for sex, age and schooling, widens the margins to match, and applies Holm’s correction across all 144 comparisons.
- `python -m unittest tests.test_survey` finds the same weights with a general-purpose optimizer, checks the margins by resampling, and reproduces the published 41%.
- `python -m survey.build` recomputes everything.
- Weighting fixes only what it’s told about. People who join online panels may differ in other ways, and the heaviest person counts 5.3 times. The survey groups age 60 with 45 to 59, so one fifth of the 60 to 64 group moves down to match.
- Survey: [FiveThirtyEight](https://github.com/fivethirtyeight/data/tree/master/flying-etiquette-survey), collected by SurveyMonkey, CC BY 4.0. Country figures: [2010 Census, table DP-1](https://files.hawaii.gov/dbedt/census/Census_2010/demographic/demo_profile/2010demoprof_us.pdf), and the March 2013 Current Population Survey through [NCES table 104.30](https://nces.ed.gov/programs/digest/d13/tables/dt13_104.30.asp). Font: Figtree, SIL Open Font License.
</details>

## Stop the line?

<p align="center"><img src="docs/screenshots/linewatch.webp" alt="Three alarm rules on the same chip factory data: one stops the line 15 times, the others once" width="100%"></p>

A factory measures what it makes and plots it on a **control chart**. When a point falls outside the limits, someone stops the line. Set the limits wrong and the factory keeps stopping for nothing.

**Download the repo and open [`linewatch/index.html`](linewatch/index.html) in a browser.** Nothing to install. It uses 450 real line-width measurements from a chip factory, published by the U.S. National Institute of Standards and Technology (NIST).

- **15 stops or 1.** On 30 boxes of wafers, the textbook limits raise 15 alarms. They assume all boxes are alike, but 54% of the variation is between boxes. Limits set from box-to-box differences raise one.
- **A fault no alarm would catch.** The top of a wafer prints wider than the middle on 89 of 90 wafers. It never changes, so no chart flags it, but it can be fixed.
- **Fast or calm, not both.** A slider shows how long four rules take to notice a real shift, and how often each cries wolf.
- **Check the ruler.** Five probes measured the same wafers. Probe 2362 read low in all 10 comparisons.

<details>
<summary>How it is checked, and its limits</summary>

- The split of variation matches the figures NIST publishes for this data (0.2645, 0.0500 and 0.1755).
- Waiting times match published tables: 370 and 43.9 points for three-sigma limits, about 92 for the Western Electric rules, about 500 for the running average (EWMA).
- `python -m linewatch.build` recomputes everything. `python -m unittest tests.test_linewatch` runs the tests.
- Limits come from the same 30 boxes they judge, as in a first study of any line. Nobody recorded which boxes were truly faulty, so the alarms on real data cannot be scored as right or wrong. Waiting times assume bell-shaped, unrelated points.
- The files carry NIST's public-domain notice. NIST does not endorse this project.
</details>

## Headline tests

A retrospective experiment-analysis workbench built with **Python, SQL/SQLite, SciPy and JavaScript**. It uses the complete, real **Upworthy Research Archive**: 32,487 experiments, 150,817 headline-and-image packages, 538,272,878 impressions and 8,182,674 clicks.

![Actual package-rate workflow](docs/screenshots/packages.jpg)

The interface puts source counts and intervals first: a monthly quality ruler, searchable experiment rail, package-rate and difference plots, original-record inspection, and a drawer for versioned analysis specifications. Sora and Source Serif 4 are bundled locally under the SIL Open Font License. Desktop and mobile use the same dark oxblood instrument layout.

## What the project does

- Verifies the exact publisher CSV bytes, preserves every original field and imports all three archive partitions in one SQLite transaction.
- Applies a clearly labeled **project-derived** exclusion from the publisher’s 2024 randomization warning. Any arm inside the inclusive date window flags the whole test; original files remain unchanged.
- Computes pointwise Wilson rates, Newcombe differences, Bonferroni family intervals and Holm-adjusted p-values for the complete comparator family. Sparse count tables use Fisher exact tests.
- Saves retrospective specifications with idempotent creation, optimistic revision checks, durable audit history and immutable frozen versions. Exports bind both source rows and the statistical implementation.
- Preserves the original aggregate experiment calculator and sample-size planner at `/legacy`.

**25,424 experiments pass the project’s quality rules.** The 7,019 warning-window tests remain inspectable, but outcome comparisons are withheld. Other exclusions cover incomplete package identifiers. Eligibility does not establish original randomization, independent people or fixed-horizon stopping.

![Actual difference intervals](docs/screenshots/differences.jpg)

Holm p-values and Bonferroni intervals are labeled as different procedures. There is no correction across archive searches or changed comparators, no reconstructed participant logs, and no claim that a retrospective saved specification is preregistration. See [the statistical contract](docs/METHODS.md).

## Run locally

Requires Python 3.11–3.13. All source data needed to run is committed; there is no API key, paid service or live data dependency.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: . .venv/bin/activate
python -m pip install -r requirements.txt
python run.py --port 8909
```

Open **http://127.0.0.1:8909**. First startup creates the source-bound SQLite cache; later startups validate its projections. State is stored in the ignored `data/` directory. Use `--database path/to/separate.db` for a separate workspace. This loopback demonstration is not a production internet service.

A useful walkthrough is the `climate` search and source ID `553082bb3734610024bb0000`: six packages, identical headlines, different image IDs. Its 12,141 impressions demonstrate why a package comparison cannot automatically be described as a headline-only effect.

## Verification

The retained [independent reconciliation](evidence/independent-reconciliation.json) checks **all 150,817 original rows and all 32,487 SQLite experiment projections** without importing application code. It also checks **413 deterministic real-data cases, 1,308 contrasts and 9,848 numerical assertions** through separate Wilson/chi-square implementation paths. Maximum observed discrepancy: **2.51 × 10⁻¹⁴**. Fisher checks share SciPy and are labeled accordingly.

The local suite has **35 Python tests and 11 Node tests**, including actual HTTP requests, concurrent writes, malformed inputs, source corruption and deferred UI responses. [Actual process-death drills](evidence/process-recovery.json) terminate owned children before commit and after commit-before-ack; retries preserve one complete archive. Controlled fixtures are explicitly separate from publisher data.

```sh
python -m unittest discover -s tests -v
node --test
python check_js.py
python scripts/qualify_lifecycle.py
python scripts/build_archive.py
python scripts/verify_archive.py
python scripts/verify_sql.py
```

The [hosted workflow](.github/workflows/test.yml) runs cross-platform core checks, full source reconciliation/recomputation and an actual Chromium workflow with downloads and recording. Its current execution status is recorded in [validation evidence](evidence/validation.json); authored checks are not counted as executed before that run.

## App in practice

These are screenshots of the running application, not generated mockups. [Capture provenance](docs/screenshots/manifest.json) records exact files, dimensions and workflow context.

| Workflow | Actual screenshot |
| --- | --- |
| Source package counts and Wilson intervals | [Package rates](docs/screenshots/packages.jpg) |
| Pointwise and family difference intervals | [Differences](docs/screenshots/differences.jpg) |
| Preserved original CSV fields | [Source records](docs/screenshots/source-records.jpg) |
| Source-quality exclusions | [Archive quality](docs/screenshots/archive-quality.jpg) |
| Saved, revised and frozen analysis | [Specification](docs/screenshots/specification.jpg) |
| Warning-window experiment | [Excluded record](docs/screenshots/excluded.jpg) |
| Narrow-screen workflow | [Mobile](docs/screenshots/mobile.jpg) |
| Narrow-screen difference intervals | [Mobile differences](docs/screenshots/mobile-differences.jpg) |
| Retained original calculator | [Aggregate lab](docs/screenshots/legacy.jpg) |

<details>
<summary>More actual workflow screenshots</summary>

![Original source record inspection](docs/screenshots/source-records.jpg)

![Archive quality rules and counts](docs/screenshots/archive-quality.jpg)

![Saved, revised and frozen retrospective specification](docs/screenshots/specification.jpg)

![Excluded experiment with outcome comparisons withheld](docs/screenshots/excluded.jpg)

![Actual mobile package workflow](docs/screenshots/mobile.jpg)

![Actual mobile difference intervals](docs/screenshots/mobile-differences.jpg)

![Retained dark aggregate calculator with authored inputs](docs/screenshots/legacy.jpg)

</details>

The two actual downloaded analyses are retained in [browser analysis](evidence/browser-analysis.json) and [frozen analysis](evidence/browser-frozen-analysis.json). [Independent source/numerical verification](evidence/browser-export-verification.json) reconciles those exact bytes to publisher rows; [independent SQLite verification](evidence/browser-sqlite-verification.json) matches the complete saved specification and every historical payload/timestamp.

## Data source

Data: Matias, Munger, Aubin Le Quéré and Ebersole’s [Upworthy Research Archive](https://upworthy.natematias.com/), published through [OSF](https://osf.io/jd64p/) under **CC BY 4.0**. The committed files are lossless wrappers of official version-1 CSVs from May 2021, **not a corrected archive**. [Source hashes](archive/source/sources.json), [the derived warning policy](archive/source/randomization-notice.json), [attribution](archive/ATTRIBUTION.md) and [full provenance](docs/PROVENANCE.md) are retained. Original application code is MIT; source-derived data and font licenses remain separate.

[Architecture](docs/ARCHITECTURE.md) · [Runbook](docs/RUNBOOK.md) · [Threat model](docs/THREAT_MODEL.md) · [Historical aggregate lab](docs/LEGACY.md)

The repository preserves its genuine history from the original [Portfolio Lab](https://github.com/Michaelhoang8/portfolio-lab) extraction at `ce14f2cf297c6dfbd5895b9138626b7e69530ec0`. No history is backdated.

All [five hosted jobs passed](https://github.com/Michaelhoang8/experiment-studio/actions/runs/46316852126) for implementation commit `02790a5`, including Windows/Linux core checks, full-source numerical reproduction and actual Chromium workflows. [Retained run evidence](evidence/ci/run.json) · [browser checks](evidence/ci/workflow.json) · [actual automated recording, MP4, 4.08 seconds](evidence/ci/browser-run.mp4). This rapid CI recording includes the documented controlled text-injection fixture; it is not a human work log.
