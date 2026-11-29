# Evidence map

| File | Executed scope |
| --- | --- |
| `source-profile.json` | Initial direct publisher CSV profile; original counts and missing fields |
| `archive-import.json` | Final source-bound SQLite import, quality groups and exact totals |
| `analysis-cases.json.gz` | 413 deterministic real-source analysis cases, including changed comparators and all exceptional quality groups |
| `independent-reconciliation.json` | Every original CSV/SQLite row and experiment projection; 9,848 numerical checks without app imports |
| `sql-reconciliation.json` | Actual conservation/component-composition SQL, foreign keys, ordinal continuity and an observed search plan |
| `oracle-mutations.json` | Independent oracle rejects missing cases, altered probabilities and changed implementation bindings in actual subprocess runs |
| `process-recovery.json` | Actual owned child deaths before commit and after commit-before-ack, on labeled controlled fixtures |
| `browser-review.json` | Parent CUA: nine actual captures, native downloads, save/revise/freeze/reload, desktop/mobile and legacy workflows |
| `browser-export-verification.json` | Actual download bytes versus publisher rows and independent statistical paths |
| `browser-sqlite-verification.json` | Root read-only exact SQLite match for saved specification and all historical payloads/timestamps |
| `validation.json` | Commands, environments, test counts and hosted/browser execution status |

Peer review, actual browser exports and screenshot provenance are recorded separately with their precise scopes. Core/HTTP fixtures are controlled data and are never presented as historical archive experiments. The full publisher archive is used for the running workbench and real-data reconciliation.
