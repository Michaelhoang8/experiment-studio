"""Fetch exact public OSF versions and retain their unmodified CSV bytes as gzip."""

from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "exploratory": (
        "608ff67f5533b40296e21e5a",
        "3vqmp",
        14260949,
        "8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce",
    ),
    "holdout": (
        "608ff68c5533b4028ee21eb8",
        "ynf3k",
        14174776,
        "93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea",
    ),
    "confirmatory": (
        "608ff6aa5533b40295e207bf",
        "vy8mj",
        66517697,
        "b2a88288c88f2b67d40413c9bdbebe79a1c0b5d9a9354180549f59f3bfff685f",
    ),
}
HEADERS = {
    "User-Agent": "PortfolioDatasetResearch/1.0 (https://github.com/Michaelhoang8)"
}


def get(url):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers=HEADERS), timeout=60
    )


def main():
    destination = ROOT / "archive/source"
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for partition, (identifier, guid, expected_size, expected_sha) in SOURCES.items():
        metadata_url = "https://api.osf.io/v2/files/" + identifier + "/"
        with get(metadata_url) as response:
            metadata = json.load(response)["data"]
        attributes = metadata["attributes"]
        if (
            attributes["size"] != expected_size
            or attributes["extra"]["hashes"]["sha256"] != expected_sha
            or attributes["current_version"] != 1
        ):
            raise ValueError(
                "Publisher file changed; inspect before updating source pins"
            )
        target = destination / (partition + ".csv.gz")
        digest = hashlib.sha256()
        total = 0
        if target.exists():
            with gzip.open(target, "rb") as source:
                while chunk := source.read(1 << 20):
                    total += len(chunk)
                    digest.update(chunk)
        else:
            temporary = target.with_suffix(".partial")
            try:
                with get(metadata["links"]["download"]) as source, temporary.open(
                    "wb"
                ) as output:
                    with gzip.GzipFile(
                        filename="", fileobj=output, mode="wb", mtime=0, compresslevel=9
                    ) as compressed:
                        while chunk := source.read(1 << 20):
                            total += len(chunk)
                            if total > expected_size:
                                raise ValueError(
                                    "Publisher response exceeds pinned size"
                                )
                            digest.update(chunk)
                            compressed.write(chunk)
                if total != expected_size or digest.hexdigest() != expected_sha:
                    raise ValueError("Publisher CSV bytes differ")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
        if total != expected_size or digest.hexdigest() != expected_sha:
            raise ValueError("Retained source is corrupt")
        records.append(
            {
                "partition": partition,
                "file": target.relative_to(ROOT).as_posix(),
                "publisher_filename": attributes["name"],
                "osf_file_id": identifier,
                "osf_version": 1,
                "metadata_url": metadata_url,
                "download_url": metadata["links"]["download"],
                "publisher_modified_at": attributes["date_modified"],
                "original_bytes": total,
                "original_sha256": digest.hexdigest(),
                "gzip_bytes": target.stat().st_size,
                "gzip_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            }
        )
        print(f"Verified {partition}: {total:,} original bytes", flush=True)
    report = {
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "Upworthy Research Archive",
        "publisher": "Cornell University / Matias, Munger, Aubin Le Quere, Ebersole",
        "license": "CC BY 4.0",
        "license_statement": "https://upworthy.natematias.com/",
        "archive": "https://osf.io/jd64p/",
        "files": records,
        "transformation": "Lossless gzip wrappers only. Dataset names retain original publisher exploratory/holdout/confirmatory labels; this retrospective project is not a registered report.",
        "randomization_notice": "archive/source/randomization-notice.json",
    }
    (destination / "sources.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
