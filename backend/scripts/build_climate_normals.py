"""Build backend/data/climate_normals_1991_2020.csv from the NOAA U.S. Climate Normals.

The source is public domain. Airport and other first-order stations (USW) are all kept.
Other stations are kept only where no kept station is within MIN_SPACING_KM.
"""

from __future__ import annotations

import argparse
import csv
import tarfile
import tempfile
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from urllib.request import urlretrieve

ARCHIVE_URL = (
    "https://noaa-normals-pds.s3.amazonaws.com/normals-monthly/1991-2020/archive/"
    "us-climate-normals_1991-2020_v1.0.1_monthly_temperature_by-variable_c20230403.tar.gz"
)
VARIABLES = {
    "tavg": ("mly-normal-allall.csv", "MLY-TAVG-NORMAL"),
    "hdd": ("mly-htdd-normal.csv", "MLY-HTDD-NORMAL"),
    "cdd": ("mly-cldd-normal.csv", "MLY-CLDD-NORMAL"),
}
INVENTORY = "mly_inventory.txt"
MIN_SPACING_KM = 30.0
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "climate_normals_1991_2020.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the climate normals dataset.")
    parser.add_argument("--archive", type=Path, help="Path to the NOAA monthly temperature archive.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as folder:
        archive = args.archive or Path(folder) / "normals.tar.gz"
        if args.archive is None:
            urlretrieve(ARCHIVE_URL, archive)
        with tarfile.open(archive) as tar:
            for name in [INVENTORY, *(file for file, _column in VARIABLES.values())]:
                tar.extract(name, folder, filter="data")
        stations = read_inventory(Path(folder) / INVENTORY)
        values = {key: read_monthly(Path(folder) / file, column) for key, (file, column) in VARIABLES.items()}

    complete = [
        station for station in stations if all(len(values[key].get(station["id"], {})) == 12 for key in VARIABLES)
    ]
    selected = thin_stations(complete)
    with args.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            ["station_id", "name", "lat", "lng", *(f"{key}_{month:02d}" for key in VARIABLES for month in range(1, 13))]
        )
        for station in selected:
            row = [values[key][station["id"]][month] for key in VARIABLES for month in range(1, 13)]
            writer.writerow([station["id"], station["name"], station["lat"], station["lng"], *(f"{v:g}" for v in row)])
    print(f"Saved {len(selected)} of {len(complete)} stations to {args.output}")


def read_inventory(path: Path) -> list[dict]:
    stations = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stations.append(
            {
                "id": line[0:11],
                "lat": float(line[12:20]),
                "lng": float(line[21:30]),
                "name": f"{line[41:71].strip()}, {line[38:40].strip()}",
            }
        )
    return stations


def read_monthly(path: Path, column: str) -> dict[str, dict[int, float]]:
    result: dict[str, dict[int, float]] = {}
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            value = float(row[column])
            # NOAA uses large negative numbers for missing values.
            if value > -900:
                result.setdefault(row["GHCN_ID"], {})[int(row["month"])] = value
    return result


def thin_stations(stations: list[dict]) -> list[dict]:
    kept = [station for station in stations if station["id"].startswith("USW")]
    for station in stations:
        if station["id"].startswith("USW"):
            continue
        if all(distance_km(station, other) >= MIN_SPACING_KM for other in kept):
            kept.append(station)
    return sorted(kept, key=lambda station: station["id"])


def distance_km(a: dict, b: dict) -> float:
    if abs(a["lat"] - b["lat"]) > 1:
        return 111.0
    lat1, lat2 = radians(a["lat"]), radians(b["lat"])
    half = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(radians(b["lng"] - a["lng"]) / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(half))


if __name__ == "__main__":
    main()
