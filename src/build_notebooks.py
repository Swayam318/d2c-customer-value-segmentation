"""Step 5. Write and run the two notebooks in notebooks/. They call the functions in src/, so the
notebooks and the scripts cannot disagree."""

import subprocess
import sys

import nbformat as nbf
from nbclient import NotebookClient

from d2c.config import ROOT

START = """
import json
import os
import sys

import pandas as pd
from IPython.display import Image, display

while not os.path.isdir("src"):
    os.chdir("..")
sys.path.insert(0, "src")

from d2c.data import load
from d2c.features import add_features

d = add_features(load())
m = json.load(open("results/metrics.json"))
"""

EXPLORE = [
    (
        "md",
        "# 1. The data and the customer metrics\nWhat the table holds, what it cannot show, and the metrics built on it.\n\n**Practice dataset, almost certainly synthetic** (order sizes and purchase counts look evenly random and unrelated): the results show the method, not facts about a real brand.",
    ),
    (
        "code",
        START + "print(d.shape)\nd.dtypes.to_frame('type')  # column types only: no customer rows are shown",
    ),
    ("md", "## Audit\nFacts that limit what any analysis of this table can show."),
    ("code", "from d2c.data import audit\n\npd.Series(audit(d)).to_frame('value')"),
    ("code", "pd.crosstab(d['gender'], [d['subscriber'], d['discount']], margins=True)"),
    ("md", "The numbers are nearly unrelated to each other:"),
    (
        "code",
        "d[['age', 'amount', 'rating', 'previous_purchases', 'orders_a_year']].corr('spearman').round(3)",
    ),
    ("md", "## Metrics\nEach metric, how it is built and the question it answers."),
    ("code", "pd.DataFrame(m['metrics_defined']).T"),
    (
        "code",
        "d.groupby('value_tier')[['amount', 'previous_purchases', 'orders_a_year', 'promo_dependency']].mean().round(2)",
    ),
    (
        "md",
        "## The SQL layer\nThe queries in `sql/queries.sql` run on the same table in SQLite; their results are saved in `results/sql/`.",
    ),
    (
        "code",
        "for name in ['q1_loyal_vs_discount_buyers', 'q2_value_tiers', 'q6b_category_funnel']:\n    display(pd.read_csv(f'results/sql/{name}.csv'))",
    ),
    (
        "code",
        "display(Image('results/figures/pyramid.png'))\ndisplay(Image('results/figures/category_funnel.png'))",
    ),
]

SEGMENT = [
    (
        "md",
        "# 2. Loyalty, segments and the playbook\nThree loyalty definitions tested, tiers against clusters, chance checks, and the numbers behind the playbook.\n\n**Practice dataset, almost certainly synthetic** (order sizes and purchase counts look evenly random and unrelated): the results show the method, not facts about a real brand.",
    ),
    ("code", START),
    ("md", "## Three loyalty definitions"),
    (
        "code",
        "rows = {k: {**{q: v[q] for q in ('rule', 'share', 'order_amount_correlation', 'share_women')},\n"
        "            'AUC': v['predictable_from_profile']['logistic'], 'chance 95th': v['predictable_from_profile']['chance_95th']}\n"
        "        for k, v in m['loyalty']['comparison'].items() if k[:2] in ('A.', 'B.', 'C.')}\n"
        "pd.DataFrame(rows).T",
    ),
    ("code", "pd.DataFrame(m['loyalty']['signals_agree']['correlations']).round(3)"),
    ("code", "display(Image('results/figures/loyalty_tests.png'))"),
    ("md", "## Tiers against K-Means clusters"),
    (
        "code",
        "s = m['segments']\nprint('chosen k:', s['chosen_k'], 'sizes:', s['cluster_sizes'], 'agreement with tiers (ARI):', round(s['tiers_vs_clusters_ari'], 3))\nprint('weights:', s['weights'])\ndisplay(Image('results/figures/clusters.png'))",
    ),
    (
        "md",
        "## Is any difference larger than chance?\nEvery comparison, with its permutation p-value and the Benjamini-Hochberg adjustment.",
    ),
    ("code", "pd.read_csv('results/comparisons.csv').head(10)"),
    (
        "code",
        "display(Image('results/figures/geography.png'))\nprint(m['geography']['states_outside_chance_range_avg_order'], m['geography']['states_outside_chance_range_men_discounted'])",
    ),
    (
        "md",
        "## Discounted against full-price customers\nThe headline comparison, tested formally: gap, 95% bootstrap interval and permutation p, for everyone and for men alone (women were never discounted).",
    ),
    (
        "code",
        "pd.DataFrame({(k, who): v for k, g in m['discount_test'].items() for who, v in g.items()}).T.round(3)",
    ),
    ("md", "## Promotions and the sunset test"),
    (
        "code",
        "display(Image('results/figures/promo_vs_loyalty.png'))\npd.Series(m['promo']['discount_cost']).rename('cost of discounts, by assumed depth')",
    ),
    (
        "code",
        "m['sunset']['holdout']",
    ),
    (
        "md",
        "## Ideal customer profile\nTop tier against everyone else, attribute by attribute, on every customer.",
    ),
    ("code", "pd.DataFrame(m['ideal_customer']['attributes']).T.round(3)"),
]


if __name__ == "__main__":
    (ROOT / "notebooks").mkdir(exist_ok=True)
    for name, cells in (("01_data_and_metrics", EXPLORE), ("02_loyalty_segments_playbook", SEGMENT)):
        nb = nbf.v4.new_notebook(
            metadata={
                "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                "language_info": {"name": "python"},
            }
        )
        nb.cells = [
            (nbf.v4.new_markdown_cell if k == "md" else nbf.v4.new_code_cell)(t.strip()) for k, t in cells
        ]
        for i, c in enumerate(nb.cells):
            c["id"] = f"cell{i}"
        NotebookClient(
            nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}
        ).execute()
        path = ROOT / "notebooks" / f"{name}.ipynb"
        nbf.write(nb, path)
        subprocess.run([sys.executable, "-m", "ruff", "format", "-q", str(path)], check=False)
        print("ran", name)
