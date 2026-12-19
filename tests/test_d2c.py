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
from d2c.promo import break_even_loss, sample_size
from d2c.stats import bh, permutation_test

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
    assert (d["estimated_yearly_spend"] == d["amount"] * d["orders_a_year"]).all()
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
    assert np.allclose(q2["revenue"], by["amount"].sum().loc[q2.index])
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
    assert m["promo"]["discounted_revenue"] == d.loc[d["discount"], "amount"].sum()
    assert m["comparisons"]["count"] == len(pd.read_csv(RESULTS / "comparisons.csv"))


def test_published_dashboard_has_no_personal_path():
    root = Path(__file__).resolve().parents[1] / "dashboard"
    if not root.exists():
        pytest.skip("dashboard not built")
    text = (root / "d2c_founder_dashboard.SemanticModel" / "definition" / "expressions.tmdl").read_text()
    assert "path\\to" in text and "Users" not in text
    for f in root.rglob("*.json"):
        json.loads(f.read_text(encoding="utf-8"))
