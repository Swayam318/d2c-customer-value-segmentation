"""Step 1. Clean the data, add the features, load them into SQLite and run every query in
sql/queries.sql. Results go to results/sql/; the cleaned table with features goes to data/
(not published, like the raw file)."""

import re
import sqlite3

import pandas as pd

from d2c.config import DB, RESULTS, ROOT
from d2c.data import load
from d2c.features import add_features

TABLE_COLUMNS = [
    "customer_id",
    "age",
    "gender",
    "item",
    "category",
    "amount",
    "state",
    "region",
    "size",
    "color",
    "season",
    "rating",
    "subscriber",
    "shipping",
    "discount",
    "previous_purchases",
    "payment",
    "orders_a_year",
    "promo_dependency",
    "estimated_yearly_spend",
    "value_score",
    "value_tier",
    "satisfaction",
    "deep_history",
]


def queries(text):
    """{name: sql} from the '-- name:' markers."""
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)[1:]
    return dict(zip(parts[::2], (p.strip() for p in parts[1::2])))


def build(d=None):
    d = add_features(load()) if d is None else d
    table = d[TABLE_COLUMNS].copy()
    for c in ("subscriber", "discount", "deep_history"):
        table[c] = table[c].astype(int)
    DB.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(DB.parent / "customers_with_features.csv", index=False)
    with sqlite3.connect(DB) as con:
        table.to_sql("customers", con, if_exists="replace", index=False)
        out = {
            name: pd.read_sql_query(sql, con)
            for name, sql in queries((ROOT / "sql" / "queries.sql").read_text()).items()
        }
    folder = RESULTS / "sql"
    folder.mkdir(parents=True, exist_ok=True)
    for name, result in out.items():
        result.to_csv(folder / f"{name}.csv", index=False)
    return out


if __name__ == "__main__":
    for name, result in build().items():
        print(f"{name}: {len(result)} rows")
