# Data and state boundaries

```text
Pinned official CSV bytes in lossless gzip wrappers
    → one-pass byte hashing + strict UTF-8 CSV parsing
    → one SQLite transaction for all three source partitions
    → immutable archive arms + experiment/quality projections
    → transactional read snapshot → statistical analysis → JSON/UI

Retrospective specification → revisioned draft → frozen version
    every change and audit entry commit in one SQLite transaction
```

`lab/archive.py` parses the same decompressed byte stream it hashes, so the parser cannot consume a separately reopened, unverified file. Original field values are kept in canonical JSON; byte identity belongs to the original CSV hash, while an experiment’s input hash identifies its ordered logical rows. No image URL or embedded source HTML is executed.

The importer checks pinned byte counts/hashes, field inventory, IDs, dates, integer counts and partition membership. The complete source contains 150,817 rows, and its input sizes bound the import. It groups this finite archive in memory; it is not a claim of constant-memory ingestion or unbounded streaming scale. Schema creation may precede an interrupted import, but archive rows and their completion metadata commit together. Retrying an already committed fingerprint validates it and does not duplicate records. A changed fingerprint requires a separate database.

Startup rebuilds every retained row projection, checks contiguous source ordinals, experiment aggregates, quality reasons, source inventory and a projection digest. The independent verification command additionally rereads the committed publisher files. The local database is owned by this application: a different process changing it between validation and requests is outside the trust boundary. These checks are not signatures or tamper-proof storage.

Reads use SQLite transactions so multi-query reports share a snapshot. All-package headline search uses bound SQL parameters and literal `%`/`_` escaping, returns at most 40 records and orders newest date then publisher ID. Source IDs, per-file row ordinals and original partitions remain visible. The quality ruler assigns an experiment to its earliest package creation month while its warning flag considers **every** arm date.

## Analysis specifications

A creation request supplies an 8–80 character idempotency ID and an explicit test/comparator/alpha/question. `BEGIN IMMEDIATE` serializes local writers. Reusing the same ID and exact canonical submitted content returns the current specification; changed content under that ID returns 409. Draft revisions require an exact current revision and append an audit entry in the same transaction. Only `draft → frozen` is allowed; a frozen specification cannot be edited or frozen again.

Each version records the original input hash, archive fingerprint, complete contrast family, method labels, implementation version, normalized-LF source hashes and actual SciPy version. Freeze checks the implementation binding. Exports recompute against the matching implementation and refuse changed source/method bindings; they do not silently reinterpret an old frozen plan with new software. Preserve the matching source checkout to reproduce historical frozen analyses.

There is no distributed consensus, authenticated multi-user workflow, remote database or production service claim. Concurrent tests exercise eight real SQLite connections, proving one create effect and one successful compare-and-update revision within this local architecture.

## Browser ownership

Source/user text is rendered through text nodes, not HTML insertion. List, detail and saved-plan requests have revision fences. A delayed response cannot replace a more recent experiment or comparator choice. Starting a new detail request immediately removes the export URL. Saving a plan is attached to the originating selection only. Unsaved form edits block freezing rather than silently exporting old settings.

Seven host-side tests execute the actual handlers with controlled delayed responses; they are not layout tests. Actual browser workflows are separately recorded in a local browser and the hosted Chromium suite, with their execution status recorded in evidence.
