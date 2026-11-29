# Provenance and reproducibility

## Original data

All three official archive partitions are retained. The publisher’s original CSV bytes are preserved inside deterministic gzip wrappers with empty embedded filenames and `mtime=0`; these are compression transformations only. [sources.json](../archive/source/sources.json) records each official OSF file ID, original filename, current version 1, modification timestamp, byte count and SHA-256, plus wrapper hashes. The total compressed payload is about 19.1 MB.

| Original partition | Experiments | Packages | Impressions | Clicks |
| --- | ---: | ---: | ---: | ---: |
| exploratory | 4,873 | 22,666 | 81,024,151 | 1,231,208 |
| holdout | 4,871 | 22,600 | 80,719,569 | 1,209,782 |
| confirmatory | 22,743 | 105,551 | 376,529,158 | 5,741,684 |
| Total | 32,487 | 150,817 | 538,272,878 | 8,182,674 |

The project did not scrape individual people or manufacture these counts. These are published aggregate package results. Publisher partition names are preserved without implying a prospective study design for this retrospective project. There is no cross-partition experiment ID overlap. All retained original fields are available in source inspection; `winner` and `significance` are not treated as statistical decisions.

The retained [package-component SQL](../queries/package_components.sql) also finds 9,382 experiments with one headline and multiple image IDs, and 5,286 with one headline and one image ID. These are descriptive two-field classifications, not proof that every other package field is identical. Original rows are never merged based on text/image similarity; other fields and exact counts remain inspectable. The executed query and conservation checks are in [SQL evidence](../evidence/sql-reconciliation.json).

## The 2024 warning

The primary [publisher notice](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html) describes a period of possible randomization problems and a suspected cache explanation, not a proven forensic cause. The project conservatively flags an experiment if any arm creation date is within 2013-06-25–2014-01-10 inclusive. Source clocks have unknown timezone. The date-window rule is a project derivation because these original May-2021 files do not contain the later publisher flag.

The notice’s exact publisher Git blob is `d288c725b4ba38157d1558a09655be3aa1b10609`; decoded Markdown SHA-256 is `9f4a41be0ff399ce9c841cff2a2b9894389064a6ce47cab5e827731066ae3a53`. [The notice record](../archive/source/randomization-notice.json) retains the URL, blob API and policy. The full article is not copied here.

The independent oracle finds 712 multi-date experiments and four crossing a warning-window boundary. It reproduces all 7,019 warning flags and the separate metadata exclusions. No warning is removed because a later local allocation diagnostic happens to look balanced.

## Software and evidence

`requirements.txt` pins NumPy 2.3.5 and SciPy 1.16.3. The core numerical implementation records its version, loaded SciPy version and normalized-LF source hashes in analysis JSON. Source and implementation bindings are checked again when freezing/exporting a specification. Hosted CI recomputes cases on Linux; its numerical oracle uses explicit small floating-point tolerances while requiring exact row identities, counts, case selection and quality labels.

Local execution includes the actual HTTP tests, a separate all-source numerical oracle and two child-process termination drills. Node deferred-response tests execute actual UI handler functions with host doubles; they are not represented as browser runs. Parent CUA screenshots and downloaded JSON come from the actual running app. Hosted Chromium recording status and exact run/source provenance are recorded separately after execution.

The original pre-rebuild screenshot `docs/app.png` is historical and is referenced only by the retained legacy description. Current screenshots are under `docs/screenshots/`. No AI-generated screenshot or simulated activity log is used.

## Fonts and licenses

Sora and Source Serif 4 are bundled from the official Google Fonts repository. [Font source metadata](../web/fonts/sources.json) records exact Git blobs, SHA-256 and byte lengths, with original OFL texts alongside the binaries. No font CDN request is required at runtime.

The archive uses CC BY 4.0. [The local license text](../archive/LICENSE-CC-BY-4.0.txt), SHA-256 `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411`, was reused byte-for-byte from this workspace’s previously verified official CC BY 4.0 legal text because the direct plain-text endpoint returned HTTP 403 during this rebuild. The [official current legal page](https://creativecommons.org/licenses/by/4.0/legalcode.en) was also checked. Dataset author attribution, source links and changes are in [archive/ATTRIBUTION.md](../archive/ATTRIBUTION.md). Original application code is MIT; font and source-data licenses are not replaced by that license.
