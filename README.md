# Experiment Studio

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

## Role and source provenance

The rebuild maps to the experimentation, SQL/Python, reproducibility and communication duties in **EQ Bank’s Data Scientist, Growth (12-month contract)** posting in Toronto. The role asks for **6+ years**, so it is a technical stretch reference, not an eligibility claim. [The verified primary posting record](docs/job-source.json) distinguishes the official API creation timestamp from an editorial posting date. No employer data, affiliation or contact is involved.

Data: Matias, Munger, Aubin Le Quéré and Ebersole’s [Upworthy Research Archive](https://upworthy.natematias.com/), published through [OSF](https://osf.io/jd64p/) under **CC BY 4.0**. The committed files are lossless wrappers of official version-1 CSVs from May 2021, **not a corrected archive**. [Source hashes](archive/source/sources.json), [the derived warning policy](archive/source/randomization-notice.json), [attribution](archive/ATTRIBUTION.md) and [full provenance](docs/PROVENANCE.md) are retained. Original application code is MIT; source-derived data and font licenses remain separate.

[Architecture](docs/ARCHITECTURE.md) · [Runbook](docs/RUNBOOK.md) · [Threat model](docs/THREAT_MODEL.md) · [Interview explanation](docs/INTERVIEW.md) · [Historical aggregate lab](docs/LEGACY.md)

The repository preserves its genuine history from the original [Portfolio Lab](https://github.com/Michaelhoang8/portfolio-lab) extraction at `ce14f2cf297c6dfbd5895b9138626b7e69530ec0`. No history is backdated.

All [five hosted jobs passed](https://github.com/Michaelhoang8/experiment-studio/actions/runs/46316852126) for implementation commit `02790a5`, including Windows/Linux core checks, full-source numerical reproduction and actual Chromium workflows. [Retained run evidence](evidence/ci/run.json) · [browser checks](evidence/ci/workflow.json) · [actual automated recording, MP4, 4.08 seconds](evidence/ci/browser-run.mp4). This rapid CI recording includes the documented controlled text-injection fixture; it is not a human work log.
