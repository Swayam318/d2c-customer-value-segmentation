import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from d2c.config import RAW, RESULTS
from d2c.data import NAMES, load
from d2c.features import add_features, tiers
from d2c.loyalty import DEFINITIONS, predictability
from d2c.promo import break_even_loss, noninferiority_size, sample_size, smallest_margin
from d2c.segments import weight_sensitivity
from d2c.stats import bh, detectable_gap, gap_interval, permutation_test, wilson

needs_data = pytest.mark.skipif(not RAW.exists(), reason="data not downloaded")


@pytest.fixture(scope="module")
def made_up(tmp_path_factory):
    """A small table in the raw format."""
    r = np.random.default_rng(0)
    n = 300
    raw = pd.DataFrame(
        {
            "Customer ID": range(1, n + 1),
            "Age": r.integers(18, 71, n),
            "Gender": r.choice(["Male", "Female"], n),
            "Item Purchased": "Shirt",
            "Category": r.choice(["Clothing", "Footwear"], n),
            "Purchase Amount (USD)": r.integers(20, 101, n),
            "Location": r.choice(["Texas", "Maine", "Ohio", "Utah"], n),
            "Size": "M",
            "Color": "Blue",
            "Season": r.choice(["Winter", "Summer"], n),
            "Review Rating": np.where(r.random(n) < 0.05, np.nan, r.uniform(2.5, 5, n).round(1)),
            "Subscription Status": r.choice(["Yes", "No"], n),
            "Shipping Type": "Standard",
            "Discount Applied": r.choice(["Yes", "No"], n),
            "Previous Purchases": r.integers(1, 51, n),
            "Payment Method": "Cash",
            "Frequency of Purchases": r.choice(
                ["Weekly", "Bi-Weekly", "Fortnightly", "Every 3 Months", "Annually"], n
            ),
        }
    )
    raw["Promo Code Used"] = raw["Discount Applied"]
    path = tmp_path_factory.mktemp("d") / "x.csv"
    raw[list(NAMES)].to_csv(path, index=False)
    return path


def test_load_merges_frequency_answers_that_mean_the_same(made_up):
    d = load(made_up)
    raw = pd.read_csv(made_up)
    same = raw["Frequency of Purchases"].isin(["Bi-Weekly", "Fortnightly"]).to_numpy()
    assert (d.loc[same, "orders_a_year"] == 26).all()
    assert d["region"].notna().all() and d["discount"].dtype == bool


@pytest.mark.parametrize(
    "change",
    [
        lambda x: x.drop(columns="Previous Purchases"),
        lambda x: x.assign(**{"Discount Applied": "maybe"}),
        lambda x: x.assign(**{"Frequency of Purchases": "Hourly"}),
        lambda x: pd.concat([x, x.head(1)]),
        lambda x: x.assign(**{"Location": "Atlantis"}),
    ],
)
def test_a_broken_file_is_refused(made_up, tmp_path, change):
    bad = tmp_path / "bad.csv"
    change(pd.read_csv(made_up)).to_csv(bad, index=False)
    with pytest.raises(ValueError):
        load(bad)


def test_tiers_have_the_stated_sizes():
    t = tiers(np.random.default_rng(1).random(1000))
    counts = pd.Series(t).value_counts()
    assert counts.to_dict() == {"High": 300, "Middle": 300, "Top": 200, "Low": 200}


def test_features(made_up):
    d = add_features(load(made_up))
    assert "estimated_yearly_spend" not in d  # dropped: stated frequency contradicts history
    top = d["value_tier"] == "Top"
    assert d.loc[top, "amount"].mean() > d.loc[~top, "amount"].mean()  # by construction
    assert (d.loc[d["rating"].isna(), "satisfaction"] == "Unknown").all()
    assert (
        d.loc[d["value_tier"] == "Top", "value_score"].min()
        > d.loc[d["value_tier"] == "Low", "value_score"].max()
    )


def test_bh_matches_the_textbook_example():
    assert np.allclose(bh([0.01, 0.04, 0.03, 0.005]), [0.02, 0.04, 0.04, 0.02])


def test_permutation_test_finds_a_real_gap_and_not_a_fake_one():
    r = np.random.default_rng(0)
    groups = np.repeat(["a", "b"], 200)
    real = r.normal(0, 1, 400) + (groups == "b") * 0.6
    assert permutation_test(real, groups, 500)["p"] < 0.01
    assert permutation_test(r.normal(0, 1, 400), groups, 500)["p"] > 0.05


def test_promo_arithmetic():
    assert break_even_loss(0.2, 0.5) == pytest.approx(0.4)  # keep 60%: 0.6 * 0.5 = 0.5 - 0.2
    assert break_even_loss(0.5, 0.4) == 1.0
    assert 380 <= sample_size(0.5, 0.10) <= 395  # the usual answer is about 385-389


@needs_data
def test_the_data_is_what_we_think():
    d = load()
    assert len(d) == 3900 and d["state"].nunique() == 50
    assert not (d["gender"].eq("Female") & d["discount"]).any()
    assert not (d["subscriber"] & ~d["discount"]).any()


@needs_data
def test_sql_agrees_with_pandas():
    d = add_features(load())
    q2 = pd.read_csv(RESULTS / "sql" / "q2_value_tiers.csv").set_index("value_tier")
    by = d.groupby("value_tier")
    assert np.allclose(q2["order_value"], by["amount"].sum().loc[q2.index])
    assert (q2["customers"] == by.size().loc[q2.index]).all()
    q1 = pd.read_csv(RESULTS / "sql" / "q1_loyal_vs_discount_buyers.csv")
    assert q1["customers"].sum() == len(d)
    loyal_discounted = q1[(q1["loyalty"].str.startswith("Loyal")) & (q1["latest_order"] == "Discounted")][
        "customers"
    ].item()
    assert loyal_discounted == int((d["deep_history"] & d["discount"]).sum())
    states = pd.read_csv(RESULTS / "sql" / "q3_states.csv").set_index("state")
    men = d[d["gender"].eq("Male")].groupby("state")["discount"].mean() * 100
    assert np.allclose(states["pct_men_discounted"], men.loc[states.index].round(1))


@needs_data
def test_saved_results_match_the_data():
    m = json.load(open(RESULTS / "metrics.json"))
    d = add_features(load())
    assert m["sunset"]["customers"] == int((d["deep_history"] & d["discount"]).sum())
    assert m["promo"]["discounted_value"] == d.loc[d["discount"], "amount"].sum()
    assert m["comparisons"]["count"] == len(pd.read_csv(RESULTS / "comparisons.csv"))


def test_published_dashboard_has_no_personal_path():
    root = Path(__file__).resolve().parents[1] / "dashboard"
    if not root.exists():
        pytest.skip("dashboard not built")
    text = (root / "d2c_founder_dashboard.SemanticModel" / "definition" / "expressions.tmdl").read_text()
    assert "path\\to" in text and "Users" not in text
    for f in root.rglob("*.json"):
        json.loads(f.read_text(encoding="utf-8"))


def test_wilson_interval():
    low, high = wilson(0.5, 100)
    assert low == pytest.approx(0.404, abs=0.002) and high == pytest.approx(0.596, abs=0.002)
    low, high = wilson(0.01, 207)
    assert 0 < low < 0.01 < high < 0.05  # never below zero, unlike the clipped normal interval


def test_power_helpers():
    assert noninferiority_size(0.5, 0.10) == 310  # (1.645 + 0.842)^2 * 0.5 / 0.01, rounded up
    assert smallest_margin(0.5, 310) <= 0.10 < smallest_margin(0.5, 300)
    assert detectable_gap(1, 100, 100) == pytest.approx(2.80 * np.sqrt(0.02), rel=1e-3)


def test_gap_interval_covers_the_truth():
    r = np.random.default_rng(1)
    g = gap_interval(r.normal(1, 1, 2000), r.normal(0, 1, 2000))
    assert g["low"] < 1 < g["high"] and g["high"] - g["low"] < 0.2


def test_full_price_definition_leaves_out_the_columns_that_fix_the_discount(made_up):
    d = add_features(load(made_up))
    c = DEFINITIONS["C. Full-price regular"]
    out = predictability(d, c["make"](d), c["uses"] + c["leaks"], shuffles=0)
    assert not {"discount", "subscriber", "gender", "previous_purchases"} & set(out["inputs"])


def test_weight_sensitivity_is_a_share(made_up):
    w = weight_sensitivity(add_features(load(made_up)), draws=20)
    assert 0 <= w["worst_5pct_kept"] <= w["median_kept"] <= 1


@needs_data
def test_saved_results_come_from_this_data_and_code():
    m = json.load(open(RESULTS / "metrics.json"))
    assert m["audit"]["data_sha256"] == hashlib.sha256(RAW.read_bytes()).hexdigest()
    d = add_features(load())
    saved = {t["value_tier"]: t["customers"] for t in m["value_tiers"]}
    assert saved == d["value_tier"].value_counts().to_dict()  # tiers from the current score


@needs_data
def test_map_colours_only_the_average_order_test():
    m = json.load(open(RESULTS / "metrics.json"))
    st = pd.read_csv(RESULTS / "dashboard" / "states.csv")
    coloured = sorted(st.loc[st["outside_chance_range"] == "Yes", "state"])
    assert coloured == sorted(m["geography"]["states_outside_chance_range_avg_order"])
    flagged = sorted(st.loc[st["discount_use_outside_chance_range"] == "Yes", "state"])
    assert flagged == sorted(m["geography"]["states_outside_chance_range_men_discounted"])


@needs_data
def test_loyalty_intervals_are_clean_shares():
    text = (RESULTS / "dashboard" / "segments.csv").read_text()
    seg = pd.read_csv(RESULTS / "dashboard" / "segments.csv")
    assert "-0.0" not in text and (seg["loyal_low_pct"] >= 0).all() and (seg["loyal_high_pct"] <= 100).all()
