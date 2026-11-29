# Upworthy Research Archive

Dataset authors: J. Nathan Matias, Kevin Munger, Marianne Aubin Le Quéré and Charles Ebersole. Publisher: Cornell University, in collaboration with Upworthy.

Original publication: [The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media](https://doi.org/10.1038/s41597-021-00934-7). Dataset: [official OSF archive](https://osf.io/jd64p/). The [publisher’s archive site](https://upworthy.natematias.com/) states **Creative Commons Attribution 4.0**. The complete license is retained in [LICENSE-CC-BY-4.0.txt](LICENSE-CC-BY-4.0.txt).

The three `source/*.csv.gz` files are lossless gzip wrappers around the exact official CSV bytes, not edited CSVs. Source URLs, OSF version, publisher hashes, wrapper hashes and retrieval metadata are in [source/sources.json](source/sources.json).

Changes made by this project: normalized SQLite projections; derived package/experiment identifiers; quality exclusions based on the publisher’s 2024 notice; statistical calculations; source-linked UI and analysis exports. The source archive itself is **not corrected**. Source-derived JSON reports, screenshots containing headlines and exported analysis data retain CC BY 4.0 attribution. The authors and publisher do not endorse this project.

The original `exploratory`, `holdout` and `confirmatory` partition names are preserved. Using those file names does not make this retrospective portfolio analysis a registered report.
