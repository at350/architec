"""Build backend/data/grid_regions.csv, the EPA eGRID region at each U.S. ZIP code area.

Sources:
- app/data/zip.csv from https://github.com/USEPA/power-profiler (MIT), the EPA table of ZIP codes and eGRID regions.
- The metadata file of the eeweather package (Apache 2.0, OpenEEmeter), for the location of each ZIP code area.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "grid_regions.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the grid region dataset.")
    parser.add_argument("zip_table", type=Path, help="Path to power-profiler/app/data/zip.csv")
    parser.add_argument("metadata", type=Path, help="Path to eeweather/resources/metadata.db")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    with args.zip_table.open(newline="", encoding="utf-8-sig") as file:
        regions = {row["zip"]: row["SUBRGN"] for row in csv.DictReader(file) if row["Predominant Utility"] == "1"}
    connection = sqlite3.connect(args.metadata)
    locations = connection.execute("SELECT zcta_id, latitude, longitude FROM zcta_metadata").fetchall()
    connection.close()
    rows = sorted(
        {(f"{float(lat):.2f}", f"{float(lng):.2f}", regions[code]) for code, lat, lng in locations if code in regions}
    )
    with args.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["lat", "lng", "region"])
        writer.writerows(rows)
    print(f"Saved {len(rows)} locations to {args.output}")


if __name__ == "__main__":
    main()
