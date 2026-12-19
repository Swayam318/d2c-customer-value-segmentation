"""Customer-level metrics. Each one answers a question the brand asks; see METRICS."""

import numpy as np
import pandas as pd

from .config import DEEP_HISTORY, SATISFIED, TIERS, UNHAPPY

METRICS = {
    "promo_dependency": (
        "Did the customer's latest order need a discount? 1 if a discount was applied, else 0.",
        "Who buys only when there is a deal. Discount and promo code are identical in this data, so they count once.",
    ),
    "orders_a_year": (
        "Orders a year implied by the customer's stated purchase frequency.",
        "How often a customer comes back: the closest thing to retention without timestamps.",
    ),
    "estimated_yearly_spend": (
        "Latest order amount times orders a year.",
        "What a customer is worth per year, if the latest order is typical. An estimate: only one order is recorded.",
    ),
    "value_score": (
        "Average percentile of order amount, previous purchases and orders a year (equal weights).",
        "One ranking of customers by worth, from spend, history and cadence together.",
    ),
    "value_tier": (
        "Top 20%, High 30%, Middle 30%, Low 20% of the value score (equal scores share a tier).",
        "Who to protect, grow or leave alone.",
    ),
    "satisfaction": (
        f"Satisfied if the rating is {SATISFIED} or more, unhappy if {UNHAPPY} or less, else neutral; unknown if missing.",
        "Whether value comes with goodwill, or is at risk.",
    ),
    "deep_history": (
        f"{DEEP_HISTORY} or more previous purchases (the top quarter).",
        "Customers who have already bought many times: the plainest sign of loyalty.",
    ),
}
VALUE_PARTS = ["amount", "previous_purchases", "orders_a_year"]


def percentile(x):
    return pd.Series(x).rank(pct=True).to_numpy()


def value_score(d, weights=(1, 1, 1)):
    w = np.asarray(weights, float) / np.sum(weights)
    return sum(wi * percentile(d[c]) for wi, c in zip(w, VALUE_PARTS))


def tiers(score):
    """Value tier from a score: the best 20% are Top, and so on. A customer exactly on a boundary
    goes to the lower tier. Customers with equal scores share a tier, so sizes can differ by one or two."""
    cut = np.cumsum([share for _, share in TIERS])
    rank = 1 - percentile(score)  # 0 for the best customer
    names = np.array([name for name, _ in TIERS])
    return names[np.minimum(np.searchsorted(cut, rank + 1e-12, side="right"), len(TIERS) - 1)]


def satisfaction(rating):
    return np.select(
        [rating.isna(), rating >= SATISFIED, rating <= UNHAPPY],
        ["Unknown", "Satisfied", "Unhappy"],
        "Neutral",
    )


def add_features(d):
    d = d.copy()
    d["promo_dependency"] = d["discount"].astype(int)
    d["estimated_yearly_spend"] = d["amount"] * d["orders_a_year"]
    d["value_score"] = value_score(d)
    d["value_tier"] = tiers(d["value_score"])
    d["satisfaction"] = satisfaction(d["rating"])
    d["deep_history"] = d["previous_purchases"] >= DEEP_HISTORY
    return d
