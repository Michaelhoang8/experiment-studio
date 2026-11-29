# Original aggregate lab

The following is the pre-rebuild project description. Its screenshot is historical; the current `/legacy` route uses the new dark palette and bundled fonts. Current startup and validation commands are in the root README.

# Experiment Studio

Conversion experiments with uncertainty intervals, hypothesis context, and sample-size planning.

![Experiment Studio preview](app.png)

The analysis desk shows one saved experiment at a time, with a shared-axis Wilson interval plot, conversion counts, and comparison evidence. The plot uses an automatic upper bound displayed on its axis; on narrow screens it scrolls internally. Chart transitions respect both the motion preference and reduced-motion settings.

## Run

Requires Python 3.11+; no third-party runtime dependencies. Clone this repository and run from its root:

```sh
python run.py
```

Open http://127.0.0.1:8000/. Use `python run.py --port 8001` to run alongside another app.
Create records using the forms. This app starts with an empty, independent database.

SQLite state lives in `data/experiment-studio.db` and is ignored by Git. `--database /path/to/app.db` selects another database. Uploaded analysis input is processed in memory. No other repository or shared service is required.

## API example

`examples/request.json` contains a fictional request body and its endpoint. Browser analysis requests use `Content-Type: application/json` and `X-Portfolio-Client: browser`; Notes requests use `X-API-Key`. All routes are local to this app.

## Architecture

The browser uses plain JavaScript and CSS, a loopback Python HTTP server validates requests, and domain functions produce the reports or transactional writes. `portfolio/` is the retained internal Python package name; this repository serves only **Experiment Studio**. Its database contains only this app's tables. Shared validation, CSV helpers, and visual utilities have local copies, so changes can be released independently.

## Verify

```sh
python -m unittest discover -s tests -v
python check_js.py
node --test
```

Node.js 22+ is used for frontend checks only. GitHub Actions tests Linux on Python 3.11–3.13 and Windows on Python 3.13.

## Scope

Designed as a local portfolio/demo application. The standard-library server is not a production internet deployment. There is no multi-user authentication or tenant isolation.

## Source provenance

Extracted from [Portfolio Lab](https://github.com/Michaelhoang8/portfolio-lab) at commit `ce14f2cf297c6dfbd5895b9138626b7e69530ec0`. The original repository retains the genuine development history. This repository begins with the standalone extraction; history has not been backdated. Runtime databases and credentials were not copied.
