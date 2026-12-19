"""Step 2. Every analysis behind the report, the playbook and the dashboard. Writes
results/metrics.json and the figures in results/figures/.

Every difference between groups is checked against chance: a permutation test for each
comparison, then Benjamini-Hochberg across all of them, because with dozens of comparisons a
few will look large by luck."""

import hashlib
import json

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from d2c.config import FIGURES, RAW, RESULTS
from d2c.data import audit, load
from d2c.features import METRICS, add_features
from d2c.loyalty import DEFINITIONS, compare_definitions, signals_agree
from d2c.promo import (
    DEPTHS,
    MARGINS,
    break_even_loss,
    discount_cost,
    noninferiority_size,
    order_value,
    smallest_margin,
)
from d2c.segments import segment
from d2c.stats import bh, detectable_gap, gap_interval, group_table, permutation_test, shrink, wilson
from figures import draw_all
from run_sql import build

CHOSEN = "A. Purchase history"
SHUFFLES = 200
GROUPINGS = [
    "discount",
    "category",
    "season",
    "state",
    "region",
    "gender",
    "subscriber",
    "payment",
    "shipping",
    "size",
    "age_band",
]
MEASURES = {
    "previous_purchases": "previous purchases",
    "amount": "order amount",
    "deep_history": "share loyal",
}


def age_band(age):
    return pd.cut(age, [17, 29, 44, 59, 70], labels=["18-29", "30-44", "45-59", "60-70"]).astype(str)


def all_comparisons(d):
    """Every grouping against every measure, plus discount use among men (women never get one)."""
    rows = []
    for g in GROUPINGS:
        for m, label in MEASURES.items():
            _, test = group_table(d, g, m)
            rows.append({"grouping": g, "measure": label, **test})
    men = d[d["gender"].eq("Male")]
    for g in ["category", "season", "state", "region", "payment", "shipping", "size", "age_band"]:
        _, test = group_table(men, g, "discount")
        rows.append({"grouping": g, "measure": "discount use (men)", **test})
    table = pd.DataFrame(rows)
    table["p_adjusted"] = bh(table["p"])
    return table.sort_values("p").reset_index(drop=True)


def geography(d):
    """States ranked on spend and full-price buying, before and after allowing for chance."""
    men = d[d["gender"].eq("Male")]
    s = d.groupby("state").agg(
        customers=("amount", "size"), avg_order=("amount", "mean"), region=("region", "first")
    )
    m = men.groupby("state").agg(men=("discount", "size"), men_discounted=("discount", "mean"))
    s = s.join(m)
    overall, within = d["amount"].mean(), d["amount"].var()
    between = max(s["avg_order"].var() - (within / s["customers"]).mean(), 1e-9)
    s["avg_order_shrunk"] = shrink(s["avg_order"], s["customers"], overall, between, within)
    p_all = men["discount"].mean()
    between_p_raw = s["men_discounted"].var() - (p_all * (1 - p_all) / s["men"]).mean()
    between_p = max(between_p_raw, 1e-9)  # at or below zero: states vary no more than chance gives
    s["men_discounted_shrunk"] = shrink(s["men_discounted"], s["men"], p_all, between_p, p_all * (1 - p_all))
    # Brand pull: high spend and little discounting, raw and after shrinkage.
    s["pull_raw"] = s["avg_order"].rank(pct=True) + (1 - s["men_discounted"]).rank(pct=True)
    top_raw = s["pull_raw"].nlargest(5).index.tolist()
    sd_order, sd_disc = d["amount"].std(), men["discount"].std()
    outside_order = s.index[
        (s["avg_order"] - overall).abs() > 1.96 * sd_order / np.sqrt(s["customers"])
    ].tolist()
    outside_disc = s.index[(s["men_discounted"] - p_all).abs() > 1.96 * sd_disc / np.sqrt(s["men"])].tolist()
    return s.round(4), {
        "between_state_variance_amount": float(s["avg_order"].var()),
        "variance_expected_from_chance_amount": float((within / s["customers"]).mean()),
        "shrunk_range_avg_order": [float(s["avg_order_shrunk"].min()), float(s["avg_order_shrunk"].max())],
        "raw_range_avg_order": [float(s["avg_order"].min()), float(s["avg_order"].max())],
        "raw_range_men_discounted": [float(s["men_discounted"].min()), float(s["men_discounted"].max())],
        "shrunk_range_men_discounted": [
            float(s["men_discounted_shrunk"].min()),
            float(s["men_discounted_shrunk"].max()),
        ],
        "top_5_states_raw": top_raw,
        "states_outside_chance_range_avg_order": outside_order,
        "states_outside_chance_range_men_discounted": outside_disc,
        "states_expected_outside_by_luck": 0.05 * len(s),
        "customers_per_state": [int(s["customers"].min()), int(s["customers"].max())],
        "between_state_variance_men_discounted_raw": float(between_p_raw),
        "men_discounted_shrinkage_collapsed": bool(between_p_raw <= 0),
        "men_per_state": [int(s["men"].min()), int(s["men"].max())],
        # How far one typical state must sit from the rest for an 80%-power test to notice.
        "detectable_gap_avg_order_one_state": detectable_gap(
            sd_order, s["customers"].median(), len(d) - s["customers"].median()
        ),
        "detectable_gap_men_discounted_one_state": detectable_gap(
            sd_disc, s["men"].median(), len(men) - s["men"].median()
        ),
    }


def ideal_customer(d):
    """Top tier against everyone else, attribute by attribute, on every customer."""
    top = d["value_tier"].eq("Top")
    out = {}
    for attr in [
        "gender",
        "age_band",
        "category",
        "payment",
        "shipping",
        "subscriber",
        "satisfaction",
        "region",
        "season",
        "size",
    ]:
        table = pd.crosstab(d[attr], top)
        p = chi2_contingency(table)[1]
        share = table.div(table.sum(), axis=1)
        gap = (share[True] - share[False]).abs()
        v = gap.idxmax()
        p1, p2, n1, n2 = share.loc[v, True], share.loc[v, False], top.sum(), (~top).sum()
        se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
        out[attr] = {
            "p": float(p),
            "largest_gap_points": float(100 * gap.max()),
            "value_with_largest_gap": str(v),
            "largest_gap_interval_points": [
                float(100 * (p1 - p2 - 1.96 * se)),
                float(100 * (p1 - p2 + 1.96 * se)),
            ],
            "detectable_gap_points": float(100 * detectable_gap(np.sqrt(p2 * (1 - p2)), n1, n2)),
        }
    ps = bh([v["p"] for v in out.values()])
    for v, q in zip(out.values(), ps):
        v["p_adjusted"] = float(q)
    t, rest = d[top], d[~top]
    numbers = {
        c: {"top": float(t[c].mean()), "rest": float(rest[c].mean())}
        for c in ["age", "amount", "previous_purchases", "orders_a_year", "rating"]
    }
    return {
        "customers": int(top.sum()),
        "by_construction": ["amount", "previous_purchases"],  # the tier is built from these two
        "detectable_gap_points_at_50pct": float(100 * detectable_gap(0.5, top.sum(), (~top).sum())),
        "attributes": out,
        "numbers": numbers,
        "share_of_order_value": float(t["amount"].sum() / d["amount"].sum()),
    }


def sunset_plan(d):
    """The segment to test first: loyal customers (definition A) whose latest order was discounted."""
    seg = d[d["deep_history"] & d["discount"]]
    other_discounted = d[~d["deep_history"] & d["discount"]]
    value_seg = seg["amount"].sum()
    out = {
        "segment": "Loyal (38+ previous purchases) and discounted on the latest order",
        "customers": len(seg),
        "share_of_customers": len(seg) / len(d),
        "order_value": float(value_seg),
        "share_of_order_value": float(value_seg / d["amount"].sum()),
        "share_subscribers": float(seg["subscriber"].mean()),
        "avg_order": float(seg["amount"].mean()),
        "avg_order_other_discounted": float(other_discounted["amount"].mean()),
        "avg_orders_a_year": float(seg["orders_a_year"].mean()),
        "discount_cost_by_depth": {f"{x:.0%}": float(discount_cost(value_seg, x)) for x in DEPTHS},
        "break_even_order_loss": {
            f"depth {x:.0%}, margin {m:.0%}": break_even_loss(x, m) for x in DEPTHS for m in MARGINS
        },
    }
    # One-sided non-inferiority: show that ending the discount cut repeat buying by less than a margin.
    # The baseline repeat rate is unknown: 50% is a neutral planning value; the segment's stated
    # frequencies imply more, but stated frequency contradicts purchase history (see the audit).
    implied = float((1 - np.exp(-seg["orders_a_year"] / 4)).mean())  # P(at least one order in 90 days)
    wider = d[d["discount"] & d["previous_purchases"].ge(25)]
    half, wider_half = len(seg) // 2, len(wider) // 2
    out["holdout"] = {
        "design": "one-sided non-inferiority, alpha 5%, power 80%, randomised within subscribers and non-subscribers",
        "customers_per_group": half,
        "subscribers_per_group": int(seg["subscriber"].sum() // 2),
        "baseline_planning": 0.5,
        "baseline_implied_by_stated_frequency": implied,
        "tightest_margin": {f"base {b:.0%}": smallest_margin(b, half) for b in (0.5, implied)},
        "needed_per_group": {
            f"base {b:.0%}, margin {g:.0%}": noninferiority_size(b, g)
            for b in (0.5, implied)
            for g in (0.05, 0.10)
        },
        "wider_segment": "discounted on the latest order and 25+ previous purchases (the median)",
        "wider_customers": len(wider),
        "wider_tightest_margin_at_50pct": smallest_margin(0.5, wider_half),
        # The margin is not a free choice: ending the discount pays while the share of orders lost stays
        # below depth / margin, so the margin in repeat-rate points is baseline x that share.
        "margin_from_break_even_at_50pct": {
            f"depth {x:.0%}, margin {mg:.0%}": 0.5 * break_even_loss(x, mg) for x in DEPTHS for mg in MARGINS
        },
        "power_note": "Sample sizes are for the repeat rate. Power for gross profit per customer needs its "
        "spread across customers, which only the brand's own order data can give.",
    }
    h = out["holdout"]
    h["break_even_cases_this_test_can_establish"] = sum(
        v >= h["tightest_margin"]["base 50%"] for v in h["margin_from_break_even_at_50pct"].values()
    )
    h["needed_per_group_tightest_break_even"] = noninferiority_size(
        0.5, min(h["margin_from_break_even_at_50pct"].values())
    )
    return out


def dashboard_tables(d, states, sql):
    """Small summary tables for the Power BI dashboard. No customer rows, so they can be published."""
    folder = RESULTS / "dashboard"
    folder.mkdir(parents=True, exist_ok=True)
    order = {"Top": 1, "High": 2, "Middle": 3, "Low": 4}
    t = sql["q2_value_tiers"].copy()
    t["tier_order"] = t["value_tier"].map(order)
    t["pct_loyal"] = t["value_tier"].map(d.groupby("value_tier")["deep_history"].mean() * 100).round(1)
    t.to_csv(folder / "tiers.csv", index=False)

    g = d.assign(group=np.where(d["subscriber"], "Subscribers", "Not subscribed")).groupby(
        ["value_tier", "group"]
    )
    seg = g.agg(
        customers=("discount", "size"), promo=("discount", "mean"), loyal=("deep_history", "mean")
    ).reset_index()
    low, high = wilson(seg["loyal"], seg["customers"])
    seg = seg.assign(
        segment=seg["value_tier"] + " / " + seg["group"],
        tier_order=seg["value_tier"].map(order),
        promo_dependency_pct=(100 * seg["promo"]).round(1),
        loyal_pct=(100 * seg["loyal"]).round(1),
        loyal_low_pct=np.clip(np.round(100 * low, 1), 0, None) + 0.0,  # no "-0.0" at a 0% share
        loyal_high_pct=(100 * high).round(1),
    ).drop(columns=["promo", "loyal"])
    seg.to_csv(folder / "segments.csv", index=False)

    st = states.reset_index()
    men = d[d["gender"].eq("Male")]
    sd_o, sd_d, mo, md = d["amount"].std(), men["discount"].std(), d["amount"].mean(), men["discount"].mean()
    far_o = (st["avg_order"] - mo).abs() > 1.96 * sd_o / np.sqrt(st["customers"])
    far_d = (st["men_discounted"] - md).abs() > 1.96 * sd_d / np.sqrt(st["men"])
    pd.DataFrame(
        {
            "state": st["state"],
            "region": st["region"],
            "customers": st["customers"],
            "avg_order": st["avg_order"].round(2),
            "avg_order_after_chance": st["avg_order_shrunk"].round(2),
            "men_discounted_pct": (100 * st["men_discounted"]).round(1),
            "men_discounted_after_chance_pct": (100 * st["men_discounted_shrunk"]).round(1),
            # One test per column; the map colours by the average-order test only.
            "outside_chance_range": np.where(far_o, "Yes", "No"),
            "discount_use_outside_chance_range": np.where(far_d, "Yes", "No"),
        }
    ).to_csv(folder / "states.csv", index=False)

    bands = pd.cut(d["previous_purchases"], [0, 12, 37, 50], labels=["12 or fewer", "13-37", "38+ (loyal)"])
    c = (
        d.assign(history=bands)
        .groupby(["category", "history"], observed=True)
        .size()
        .rename("customers")
        .reset_index()
    )
    c["pct"] = (100 * c["customers"] / c.groupby("category")["customers"].transform("sum")).round(1)
    c["band_order"] = c["history"].cat.codes + 1
    c.to_csv(folder / "category_history.csv", index=False)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    d = add_features(load())
    d["age_band"] = age_band(d["age"])
    sql = build(d.drop(columns="age_band"))
    comparisons = all_comparisons(d)
    loyalty = compare_definitions(d, SHUFFLES)
    segments, clusters = segment(d)
    states, geo = geography(d)
    states.to_csv(RESULTS / "states.csv")
    comparisons.round(4).to_csv(RESULTS / "comparisons.csv", index=False)
    discounted_vs_full = {
        m: {
            "discounted": float(d.loc[d["discount"], m].mean()),
            "full_price": float(d.loc[~d["discount"], m].mean()),
            "full_price_men": float(d.loc[~d["discount"] & d["gender"].eq("Male"), m].mean()),
        }
        for m in ["previous_purchases", "orders_a_year", "amount", "rating"]
    }
    men = d[d["gender"].eq("Male")]
    discount_test = {
        m: {
            who: {
                **gap_interval(x.loc[x["discount"], m], x.loc[~x["discount"], m]),
                "p": permutation_test(x[m], x["discount"])["p"],
            }
            for who, x in (("all", d), ("men", men))
        }
        for m in ["previous_purchases", "amount"]
    }
    audit_facts = audit(d)
    audit_facts["data_sha256"] = hashlib.sha256(RAW.read_bytes()).hexdigest()
    out = {
        "audit": audit_facts,
        "discount_test": discount_test,
        "metrics_defined": {k: {"how": v[0], "why": v[1]} for k, v in METRICS.items()},
        "loyalty": {
            "definitions": {k: v["rule"] for k, v in DEFINITIONS.items()},
            "signals_agree": signals_agree(d),
            "comparison": loyalty,
            "chosen": CHOSEN,
        },
        "comparisons": {
            "count": len(comparisons),
            "below_005_raw": int((comparisons["p"] < 0.05).sum()),
            "below_005_adjusted": int((comparisons["p_adjusted"] < 0.05).sum()),
            "smallest": comparisons.head(8).round(4).to_dict("records"),
        },
        "discounted_vs_full_price": discounted_vs_full,
        "value_tiers": sql["q2_value_tiers"].to_dict("records"),
        "segments": segments,
        "promo": order_value(d),
        "geography": geo,
        "ideal_customer": ideal_customer(d),
        "sunset": sunset_plan(d),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(RESULTS / "metrics.json", "w"), indent=1, default=float)
    draw_all(d, out, sql, states, clusters)
    dashboard_tables(d, states, sql)
    print(
        f"{len(comparisons)} comparisons, {out['comparisons']['below_005_adjusted']} clear chance after adjustment"
    )


if __name__ == "__main__":
    main()
