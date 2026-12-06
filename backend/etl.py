import argparse
from pathlib import Path

import pandas as pd
from pymongo import UpdateOne

from backend.database import DATABASE_NAME, FLIGHT_KEY, connect, ensure_indexes

DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data"
COLUMNS = {
    "AIRLINE": "airline",
    "FLIGHT_NUMBER": "flight_number",
    "ORIGIN_AIRPORT": "origin",
    "DESTINATION_AIRPORT": "destination",
    "SCHEDULED_DEPARTURE": "scheduled_departure",
    "DEPARTURE_DELAY": "departure_delay",
    "ARRIVAL_DELAY": "arrival_delay",
    "CANCELLED": "cancelled",
    "DIVERTED": "diverted",
}


def read_reference(path, name_column):
    frame = pd.read_csv(path, dtype="string")[["IATA_CODE", name_column]]
    frame = frame.apply(lambda col: col.str.strip().replace("", pd.NA))
    frame = frame.dropna().rename(columns={"IATA_CODE": "_id", name_column: "name"})
    frame["_id"] = frame["_id"].str.upper()
    return frame.drop_duplicates("_id").to_dict("records")


def clean_flights(path):
    frame = pd.read_csv(path, dtype={"FLIGHT_NUMBER": "string", "SCHEDULED_DEPARTURE": "string"})
    source_count = len(frame)
    dates = pd.to_datetime(frame[["YEAR", "MONTH", "DAY"]], errors="coerce")
    frame = frame.rename(columns=COLUMNS)[list(COLUMNS.values())].copy()
    frame["date"] = dates
    for column in ["airline", "origin", "destination"]:
        frame[column] = frame[column].astype("string").str.strip().str.upper().replace("", pd.NA)
    frame["flight_number"] = frame["flight_number"].str.strip().str.lstrip("0")
    frame["flight_number"] = frame["flight_number"].where(frame["flight_number"].str.fullmatch(r"[0-9]{1,4}"))
    times = frame["scheduled_departure"].str.strip().str.zfill(4)
    frame["scheduled_departure"] = times.where(
        times.str.fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9]|2400")
    )
    for column in ["cancelled", "diverted"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame[column] = frame[column].where(frame[column].isin([0, 1]))

    before = len(frame)
    frame = frame.dropna(subset=[*FLIGHT_KEY, "cancelled", "diverted"])
    invalid = before - len(frame)

    before = len(frame)
    frame = frame.drop_duplicates(FLIGHT_KEY)
    duplicates = before - len(frame)

    for column in ["cancelled", "diverted"]:
        frame[column] = frame[column].astype(bool)

    for column in ["arrival_delay", "departure_delay"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    stats = {"lus": source_count, "invalides": invalid, "doublons": duplicates}
    return frame.astype(object).where(frame.notna(), None), stats


def load_records(collection, records, key_fields):
    inserted = 0
    batch = []
    for record in records:
        key = {field: record[field] for field in key_fields}
        batch.append(UpdateOne(key, {"$setOnInsert": record}, upsert=True))
        if len(batch) == 1000:
            inserted += collection.bulk_write(batch, ordered=False).upserted_count
            batch.clear()
    if batch:
        inserted += collection.bulk_write(batch, ordered=False).upserted_count
    return inserted


def import_data(db, data_dir):
    airlines = read_reference(data_dir / "airlines.csv", "AIRLINE")
    airports = read_reference(data_dir / "airports.csv", "AIRPORT")

    files = sorted(data_dir.glob("flights*.csv"))
    if not files:
        raise FileNotFoundError(f"Aucun fichier flights*.csv dans {data_dir}")
    parts = [clean_flights(path) for path in files]
    flights = pd.concat([frame for frame, _ in parts], ignore_index=True)

    before = len(flights)
    flights = flights.drop_duplicates(FLIGHT_KEY)
    cross_duplicates = before - len(flights)

    ensure_indexes(db)
    load_records(db.airlines, airlines, ["_id"])
    load_records(db.airports, airports, ["_id"])
    inserted = load_records(db.flights, flights.to_dict("records"), FLIGHT_KEY)
    return {
        "fichiers": len(files),
        "vols_lus": sum(stats["lus"] for _, stats in parts),
        "lignes_invalides": sum(stats["invalides"] for _, stats in parts),
        "doublons": sum(stats["doublons"] for _, stats in parts) + cross_duplicates,
        "lignes_valides_uniques": len(flights),
        "vols_insérés": inserted,
        "compagnies": len(airlines),
        "aéroports": len(airports),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    with connect() as client:
        print(import_data(client[DATABASE_NAME], args.data_dir))
