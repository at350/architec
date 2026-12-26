"""Build backend/data/comstock_upgrade_savings.csv, the savings of upgrades in simulated U.S. buildings.

Source: ComStock 2025 Release 3 of the National Laboratory of the Rockies (CC BY 4.0),
https://doi.org/10.25984/1876417. The script downloads four files of about 55 MB each into the given directory.

Each value is the energy that the upgrade saves in all buildings of a group, divided by the energy that they use.
It includes the buildings that already have the upgrade, because the audit does not know which controls a building has.
A negative value is more use: lights with less heat need more fuel for heating.
Buildings in California have no hot water in this release, so the fuel savings there are a little too high.
"""
from __future__ import annotations

import argparse
import csv
import tarfile
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "comstock_upgrade_savings.csv"
BASE_URL = (
    "https://oedi-data-lake.s3.amazonaws.com/nrel-pds-building-stock/end-use-load-profiles-for-us-building-stock/2025/"
    "comstock_amy2018_release_3/metadata_and_annual_results_aggregates/national/basic/csv/"
)
UPGRADES = {20: "demand_ventilation", 23: "unoccupied_ventilation", 43: "led", 44: "lighting_controls"}
FUELS = ("natural_gas", "fuel_oil", "propane", "district_heating")
# With fewer simulated buildings, the group has no row and the app uses all systems of the same building type.
MIN_BUILDINGS = 100

TYPE = "in.comstock_building_type"
SYSTEM = "in.hvac_system_type"
LIGHTING = "in.interior_lighting_generation"

BUILDING_TYPES = {
    "SmallOffice": "small_office",
    "MediumOffice": "medium_office",
    "LargeOffice": "large_office",
    "RetailStandalone": "retail",
    "RetailStripmall": "retail",
    "PrimarySchool": "k12_school",
    "SecondarySchool": "k12_school",
    "Hospital": "hospital",
    "Outpatient": "hospital",
    "Warehouse": "warehouse",
}


def system_group(name: str) -> str:
    """The answer in the audit form that agrees with a ComStock system."""
    if "chiller" in name or "chilled" in name:
        return "chiller_boiler"
    if name.startswith("PVAV"):
        return "vav"
    if "HP" in name or "heat pump" in name:
        return "vrf"
    return "packaged_rtu" if name.startswith("PSZ") else "split"


def read_upgrade(number: int, directory: Path) -> pd.DataFrame:
    path = directory / f"upgrade{number}_agg_basic.csv.gz"
    if not path.exists():
        urlretrieve(BASE_URL + path.name, path)
    use = {fuel: f"calc.weighted.{fuel}.total.energy_consumption..tbtu" for fuel in ("electricity", *FUELS)}
    saved = {fuel: f"calc.weighted.savings.{fuel}.total.energy_consumption..tbtu" for fuel in use}
    # The files have the extension .csv.gz, but they are tar archives.
    with tarfile.open(path) as archive:
        rows = pd.read_csv(
            archive.extractfile(archive.getmembers()[0]), usecols=[TYPE, SYSTEM, LIGHTING, *use.values(), *saved.values()]
        )
    electric_saved = rows[saved["electricity"]]
    fuel_saved = rows[[saved[fuel] for fuel in FUELS]].sum(axis=1)
    return pd.DataFrame(
        {
            "building_type": rows[TYPE].map(BUILDING_TYPES),
            "system": rows[SYSTEM].map(system_group),
            "has_led": rows[LIGHTING].str.contains("led"),
            "electric_saved": electric_saved,
            # The files give the use after the upgrade.
            "electric_use": rows[use["electricity"]] + electric_saved,
            "fuel_saved": fuel_saved,
            "fuel_use": rows[[use[fuel] for fuel in FUELS]].sum(axis=1) + fuel_saved,
        }
    )


def group_rows(upgrade: str, rows: pd.DataFrame) -> list[list[object]]:
    result = []
    types = [("all", rows), *rows.groupby("building_type")]
    for building_type, of_type in types:
        for system, group in [("all", of_type), *of_type.groupby("system")]:
            if len(group) < MIN_BUILDINGS:
                continue
            total = group[["electric_saved", "electric_use", "fuel_saved", "fuel_use"]].sum()
            # A group with almost no fuel gives a meaningless percentage.
            has_fuel = total.fuel_use > 0.01 * total.electric_use
            result.append(
                [
                    upgrade, building_type, system,
                    f"{total.electric_saved / total.electric_use:z.4f}",
                    f"{total.fuel_saved / total.fuel_use if has_fuel else 0:z.4f}",
                ]
            )  # fmt: skip
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the upgrade savings dataset.")
    parser.add_argument("directory", type=Path, help="Directory for the downloaded files")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)

    table = []
    for number, upgrade in UPGRADES.items():
        rows = read_upgrade(number, args.directory)
        # The form asks for the lighting, so these two groups are only the buildings with that lighting.
        if upgrade == "led":
            rows = rows[~rows.has_led]
        elif upgrade == "lighting_controls":
            rows = rows[rows.has_led]
        table.extend(group_rows(upgrade, rows))
    with args.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["upgrade", "building_type", "system", "electric_share", "fuel_share"])
        writer.writerows(table)
    print(f"Saved {len(table)} rows to {args.output}")


if __name__ == "__main__":
    main()
