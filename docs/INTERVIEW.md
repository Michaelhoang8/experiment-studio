# Explain the project conversationally

“I rebuilt an experiment-analysis tool around the real Upworthy Research Archive. It contains 32,487 tests and over 150,000 headline-and-image packages. I wanted to show the whole measurement workflow: preserve source data, identify quality problems, compare rates carefully, and make every exported result traceable.”

“The most important finding was a publisher warning about randomization problems during part of 2013–2014. The files I downloaded were the original 2021 version, so I did not pretend they already contained a correction. I added a clearly labeled date-window rule, checked every arm’s date, and withheld outcome comparisons for 7,019 affected tests. Four experiments crossed the boundary, which is why looking only at the first date would have been wrong.”

“The chart shows package rates and uncertainty. A package can change both headline and image, so I do not describe a difference as a headline-only effect. I use a fixed comparator family, Holm-adjusted p-values and separately labeled Bonferroni intervals. Those are different procedures, so they can disagree at a threshold. I also explain that the original stopping rules and participant assignments are absent; nominal retrospective calculations are not proof of a valid launch decision.”

“On the engineering side, imports are atomic and source-hash-bound. I tested a real process death just before commit, and another after commit but before the caller got an acknowledgment. Retries produced one complete archive. Analysis specifications have revisions, durable history and an immutable frozen state, and their exports are bound to both input rows and the statistical implementation.”

“For verification, a separate script reads all original CSV records and reconciles every SQLite projection without importing my application code. It also checks 413 deterministic real-data cases and 1,308 contrasts through separate numerical implementations. That validates my calculations and data handling; it does not validate the platform’s historical randomization.”

## Questions worth being ready for

- **Did you run the original experiments?** No. These are published historical aggregate tests. I built a retrospective analysis and data-quality workbench.
- **Where is the data from?** The official Cornell/Upworthy OSF archive, under CC BY 4.0. The repo includes lossless compressed originals, hashes, URLs and attribution.
- **Why not pick the highest rate as the control?** That selects using the outcome. The default comparator is a stable source-order choice, and the user’s explicit comparator and complete family are saved.
- **Are 538 million impressions 538 million people?** No. They are summed impressions; unique people or cross-experiment independence are not observable here.
- **What does the allocation diagnostic prove?** Nothing by itself about causality. It tests an explicit equal-allocation hypothesis; an imbalance can motivate investigation, but it does not identify a cache fault.
- **What would a real deployment need?** Documented assignment/stopping protocols, independent assignment units, authenticated roles, operational monitoring, durable backups and a production server. The portfolio project does not claim those exist.

Role reference: EQ Bank’s Toronto Data Scientist, Growth contract role. The posting asks for 6+ years; it is a technical stretch reference, not a claim that this project substitutes for that experience. Only experimentation, SQL/Python, reproducible analysis and communication duties are mapped. No bank customer data or employer affiliation is involved.
