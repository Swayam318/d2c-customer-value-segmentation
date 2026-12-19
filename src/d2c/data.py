"""Load and clean the raw table: one row per customer, describing their latest purchase."""

import numpy as np
import pandas as pd
from scipy.stats import chisquare

from .config import ORDERS_A_YEAR, RAW, REGION_OF

NAMES = {
    "Customer ID": "customer_id",
    "Age": "age",
    "Gender": "gender",
    "Item Purchased": "item",
    "Category": "category",
    "Purchase Amount (USD)": "amount",
    "Location": "state",
    "Size": "size",
    "Color": "color",
    "Season": "season",
    "Review Rating": "rating",
    "Subscription Status": "subscriber",
    "Shipping Type": "shipping",
    "Discount Applied": "discount",
    "Promo Code Used": "promo_code",
    "Previous Purchases": "previous_purchases",
    "Payment Method": "payment",
    "Frequency of Purchases": "frequency",
}
YES_NO = ["subscriber", "discount", "promo_code"]


def check(raw):
    """Refuse a file that is not the table this project was built on."""
    missing = set(NAMES) - set(raw.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    if raw["Customer ID"].duplicated().any():
        raise ValueError("a customer appears twice")
    for c in ["Discount Applied", "Promo Code Used", "Subscription Status"]:
        if not raw[c].isin(["Yes", "No"]).all():
            raise ValueError(f"{c} must be Yes or No")
    if not raw["Frequency of Purchases"].isin(list(ORDERS_A_YEAR)).all():
        raise ValueError("unknown purchase frequency")
    if (raw["Purchase Amount (USD)"] <= 0).any() or (raw["Previous Purchases"] < 0).any():
        raise ValueError("amounts must be positive and purchase counts not negative")


def load(path=RAW):
    raw = pd.read_csv(path)
    check(raw)
    d = raw.rename(columns=NAMES)
    for c in YES_NO:
        d[c] = d[c].eq("Yes")
    d["orders_a_year"] = d["frequency"].map(ORDERS_A_YEAR)
    d["region"] = d["state"].map(REGION_OF)
    if d["region"].isna().any():
        raise ValueError(f"state without a region: {sorted(d.loc[d['region'].isna(), 'state'].unique())}")
    return d.drop(columns="frequency")


def uniform_p(x, low, high, bins=10):
    """p-value of a chi-square test that whole numbers from low to high were drawn evenly."""
    edges = np.linspace(low - 0.5, high + 0.5, bins + 1)
    counts = np.histogram(x, bins=edges)[0]
    widths = np.diff(np.ceil(edges))  # whole numbers in each bin
    return float(chisquare(counts, len(x) * widths / widths.sum()).pvalue)


def audit(d):
    """Facts about the data that limit what it can show."""
    women, subscribers = d["gender"].eq("Female"), d["subscriber"]
    first_discounted = int(d["discount"].sum())
    return {
        "customers": len(d),
        "columns": int(d.shape[1]),
        "states": int(d["state"].nunique()),
        "missing_ratings": int(d["rating"].isna().sum()),
        "discount_equals_promo_code": bool((d["discount"] == d["promo_code"]).all()),
        "women_with_discount": int((women & d["discount"]).sum()),
        "women_subscribed": int((women & subscribers).sum()),
        "subscribers_without_discount": int((subscribers & ~d["discount"]).sum()),
        "share_women": float(women.mean()),
        "share_discounted": float(d["discount"].mean()),
        "share_men_discounted": float(d.loc[~women, "discount"].mean()),
        "file_sorted_discounted_first": bool(d["discount"].iloc[:first_discounted].all()),
        "store_pickup_orders": int(d["shipping"].eq("Store Pickup").sum()),
        "amount_range": [int(d["amount"].min()), int(d["amount"].max())],
        "previous_purchases_range": [int(d["previous_purchases"].min()), int(d["previous_purchases"].max())],
        "age_range": [int(d["age"].min()), int(d["age"].max())],
        "frequency_answers_merged": {"Bi-Weekly": "Fortnightly", "Every 3 Months": "Quarterly"},
        "stated_weekly_but_5_or_fewer_previous": int(
            (d["orders_a_year"].eq(52) & d["previous_purchases"].le(5)).sum()
        ),
        "stated_annually_but_40_or_more_previous": int(
            (d["orders_a_year"].eq(1) & d["previous_purchases"].ge(40)).sum()
        ),
        "frequency_vs_history_correlation": float(
            d[["orders_a_year", "previous_purchases"]].corr("spearman").iloc[0, 1]
        ),
        # Does each column look like it was drawn evenly from its range? (chi-square on equal-width bins)
        "uniform_test_p_previous_purchases": uniform_p(d["previous_purchases"], 1, 50),
        "uniform_test_p_amount": uniform_p(d["amount"], 20, 100),
        "largest_numeric_correlation": float(
            np.abs(
                d[["age", "amount", "rating", "previous_purchases", "orders_a_year"]].corr("spearman")
                - np.eye(5)
            )
            .max()
            .max()
        ),
    }
