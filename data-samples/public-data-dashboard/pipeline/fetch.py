"""Download the two CSO tables into data/raw/.

Both tables and their metadata are downloaded first, then saved together.
Each table is saved exactly as the CSO API serves it, as a gzipped CSV (the plain CSV is about
2 MB of repeated labels). The table's own "last updated" date is read from the JSON-stat version
and saved in data/raw/metadata.json, so the dashboard can say how fresh its numbers are.

Run from the project folder:  python -m pipeline.fetch
"""

import gzip
import json
import urllib.request
from datetime import datetime, timezone

from .config import CSO_API, RAW_DIR, TABLES

TIMEOUT_SECONDS = 120


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "public-data-dashboard/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def fetch_table(code: str) -> tuple[bytes, dict]:
    """Download one table's CSV and return it with its metadata, without writing anything."""
    csv_bytes = _get(f"{CSO_API}/{code}/CSV/1.0/en")
    if not csv_bytes.lstrip(b"\xef\xbb\xbf").startswith(b'"STATISTIC"'):
        raise ValueError(f"{code}: the CSO API did not return the expected CSV")
    stat = json.loads(_get(f"{CSO_API}/{code}/JSON-stat/2.0/en"))
    return csv_bytes, {
        "code": code,
        "title": stat["label"],
        "cso_updated": stat["updated"],
        "page": TABLES[code]["page"],
        "csv_url": f"{CSO_API}/{code}/CSV/1.0/en",
    }


def main() -> None:
    downloads = {code: fetch_table(code) for code in TABLES}
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for code, (csv_bytes, _) in downloads.items():
        # mtime=0 keeps the gzip bytes identical when the data has not changed.
        with gzip.GzipFile(RAW_DIR / f"{code}.csv.gz", "wb", mtime=0) as out:
            out.write(csv_bytes)
    tables = [table for _, table in downloads.values()]
    metadata = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tables": tables,
    }
    (RAW_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    for table in tables:
        print(f"{table['code']}: {table['title']} (CSO update {table['cso_updated'][:10]})")


if __name__ == "__main__":
    main()
