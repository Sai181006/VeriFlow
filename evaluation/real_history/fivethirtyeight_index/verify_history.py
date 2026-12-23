"""Verify the publisher's paired index.csv files and their observed field drop."""

import argparse
import csv
import hashlib
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
REPOSITORY = "https://raw.githubusercontent.com/fivethirtyeight/data"
SOURCES = {
    "before": {
        "commit": "243811d9554da444b4e9d331c749fa7209e1e068",
        "blob": "f4886f3782a5d0907435d473d0ed23d50595dfc1",
        "sha256": "debdac890a619a25741014c0fee3d12de7333f8764fc3fd6f3a3087bba932a9f",
        "header": ("dataset_url", "article_url", "live"),
    },
    "after": {
        "commit": "5b8f3fe844b9559e398ae7178d20b58c4dc53fc7",
        "blob": "8e52ee285fe5530bc0f66e9cf9ee8eb4ac8a108c",
        "sha256": "8d05250a4d8712435ecdca7b9aa6dc9dc081011006c54491154505b3ea0e8d8a",
        "header": ("dataset_url", "article_url"),
    },
}
KEY = ("dataset_url", "article_url")


def _blob_sha(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def verify() -> dict[str, int]:
    snapshots = {}
    for version, source in SOURCES.items():
        path = ROOT / f"{version}.csv"
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"{version}: SHA-256 differs from pinned file")
        if _blob_sha(raw) != source["blob"]:
            raise ValueError(f"{version}: Git blob differs from publisher commit")
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != source["header"]:
                raise ValueError(f"{version}: unexpected schema")
            snapshots[version] = list(reader)
    old, new = snapshots["before"], snapshots["after"]
    if len(old) != len(new) or len(old) < 100:
        raise ValueError("Publisher versions do not have substantial paired rows")
    old_keys = {tuple(row[name] for name in KEY) for row in old}
    new_keys = {tuple(row[name] for name in KEY) for row in new}
    if len(old_keys) != len(old) or len(new_keys) != len(new) or old_keys != new_keys:
        raise ValueError("Publisher versions lack unique matching URL pairs")
    expected = [{name: row[name] for name in KEY} for row in old]
    if new != expected:
        raise ValueError("Actual after snapshot differs from dropping only live")
    nonempty = sum(bool(row["live"]) for row in old)
    if not 0 < nonempty < len(old):
        raise ValueError("Dropped field lacks distinguishable values")
    return {"paired_rows": len(old), "nonempty_dropped_values": nonempty,
            "empty_dropped_values": len(old) - nonempty}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true",
                        help="Regenerate exact files from the pinned GitHub commits")
    args = parser.parse_args()
    if args.fetch:
        for version, source in SOURCES.items():
            url = f"{REPOSITORY}/{source['commit']}/index.csv"
            with urlopen(url, timeout=30) as response:
                raw = response.read()
            if _blob_sha(raw) != source["blob"]:
                raise ValueError(f"{version}: downloaded Git blob differs")
            (ROOT / f"{version}.csv").write_bytes(raw)
    print(verify())


if __name__ == "__main__":
    main()
