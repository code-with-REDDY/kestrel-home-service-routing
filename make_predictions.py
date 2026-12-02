from __future__ import annotations

import csv
import os
from pathlib import Path

import pandas as pd

from routing_model import predict_record, train_router


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KESTREL_DATA_DIR", ROOT / "data"))


def main() -> None:
    model, canonical_teams, aliases, handles = train_router(
        DATA_DIR / "train.csv", DATA_DIR / "teams.csv"
    )
    requests = pd.read_csv(DATA_DIR / "test_unlabelled.csv").fillna("")
    rows = []
    for record in requests.to_dict(orient="records"):
        result = predict_record(model, record, aliases, handles)
        if result["team"] not in canonical_teams:
            raise ValueError(f"Invalid predicted team for {record['request_id']}: {result['team']}")
        rows.append({"request_id": record["request_id"], "team": result["team"]})

    output = ROOT / "predictions.csv"
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["request_id", "team"])
        writer.writeheader()
        writer.writerows(rows)

    expected_ids = requests["request_id"].astype(str).tolist()
    actual_ids = [row["request_id"] for row in rows]
    if expected_ids != actual_ids or len(set(actual_ids)) != len(actual_ids):
        raise ValueError("Output request IDs are missing, duplicated, or out of input order.")
    print(f"Wrote {len(rows)} rows to {output}")


if __name__ == "__main__":
    main()
