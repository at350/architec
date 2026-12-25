"""Build backend/data/iecc_climate_zones.csv, the IECC climate zone at each U.S. ZIP code area.

The source is the metadata file of the eeweather package (Apache 2.0, OpenEEmeter), which joins
the U.S. DOE county table of IECC climate zones to Census ZIP code areas.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "iecc_climate_zones.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the climate zone dataset.")
    parser.add_argument("metadata", type=Path, help="Path to eeweather/resources/metadata.db")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    connection = sqlite3.connect(args.metadata)
    query = (
        "SELECT latitude, longitude, iecc_climate_zone, COALESCE(iecc_moisture_regime, '') FROM zcta_metadata "
        # Zones 7 and 8 have no moisture letter. In the other zones, a row without a letter is incomplete.
        "WHERE iecc_climate_zone IN ('7', '8') OR (iecc_climate_zone IS NOT NULL AND iecc_moisture_regime IS NOT NULL)"
    )
    rows = sorted(
        {
            (f"{float(lat):.2f}", f"{float(lng):.2f}", zone if zone in {"7", "8"} else zone + moisture)
            for lat, lng, zone, moisture in connection.execute(query)
        }
    )
    connection.close()
    with args.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["lat", "lng", "climate_zone"])
        writer.writerows(rows)
    print(f"Saved {len(rows)} locations to {args.output}")


if __name__ == "__main__":
    main()
