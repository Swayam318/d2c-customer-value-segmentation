"""Three competing definitions of a loyal customer, and the tests that choose between them."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import DEEP_HISTORY, SEED

MEDIAN_HISTORY = 25

DEFINITIONS = {
    "A. Purchase history": {
        "rule": f"{DEEP_HISTORY} or more previous purchases",
        "uses": ["previous_purchases"],
        "make": lambda d: d["previous_purchases"] >= DEEP_HISTORY,
    },
    "B. Buying cadence": {
        "rule": "buys monthly or more often (stated frequency)",
        "uses": ["orders_a_year"],
        "make": lambda d: d["orders_a_year"] >= 12,
    },
    "C. Full-price regular": {
        "rule": f"{MEDIAN_HISTORY} or more previous purchases and no discount on the latest order",
        "uses": ["previous_purchases", "discount"],
        # Discount is fixed by gender (women never) and subscription (subscribers always), so those
        # two columns would predict the label by rule; leave them out too.
        "leaks": ["subscriber", "gender"],
        "make": lambda d: (d["previous_purchases"] >= MEDIAN_HISTORY) & ~d["discount"],
    },
}
SIGNALS = {
    "Previous purchases": "previous_purchases",
    "Orders a year": "orders_a_year",
    "Subscriber": "subscriber",
    "Review rating": "rating",
    "Paid full price": "full_price",
}
PROFILE_NUMBERS = ["age", "amount", "rating", "previous_purchases", "orders_a_year"]
PROFILE_LABELS = [
    "gender",
    "category",
    "season",
    "size",
    "color",
    "region",
    "payment",
    "shipping",
    "subscriber",
    "discount",
]


def signals_agree(d):
    """Do the signals that should go together if loyalty were one thing actually move together?"""
    x = pd.DataFrame({k: d[v] if v != "full_price" else ~d["discount"] for k, v in SIGNALS.items()}).astype(
        float
    )
    corr = x.corr("spearman")
    off = corr.to_numpy()[np.triu_indices(len(corr), 1)]
    return {
        "correlations": corr.round(4).to_dict(),
        "largest": float(np.abs(off).max()),
        "mean_abs": float(np.abs(off).mean()),
    }


def model(kind, numbers, labels):
    prep = ColumnTransformer(
        [
            ("n", StandardScaler(), numbers),
            ("c", OneHotEncoder(handle_unknown="ignore", sparse_output=False), labels),
        ]
    )
    if kind == "logistic":
        return make_pipeline(prep, LogisticRegression(C=0.1, max_iter=2000))
    return make_pipeline(
        prep, HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, random_state=SEED)
    )


def predictability(d, target, exclude, shuffles=100, tree_shuffles=40):
    """Cross-validated AUC of predicting `target` from the profile, leaving out the columns that
    define it. A shuffled-label null shows what chance alone gives."""
    numbers = [c for c in PROFILE_NUMBERS if c not in exclude]
    labels = [c for c in PROFILE_LABELS if c not in exclude]
    x = d[numbers + labels].copy()
    if "rating" in x:
        x["rating"] = x["rating"].fillna(x["rating"].median())
    x[labels] = x[labels].astype(str)
    y = np.asarray(target, int)
    folds = StratifiedKFold(5, shuffle=True, random_state=SEED)
    out = {"inputs": numbers + labels}
    for kind in ("logistic", "boosted trees"):
        p = cross_val_predict(model(kind, numbers, labels), x, y, cv=folds, method="predict_proba")[:, 1]
        out[kind] = float(roc_auc_score(y, p))
    if not shuffles:
        return out
    rng = np.random.default_rng(SEED)
    null = []
    for _ in range(shuffles):
        z = rng.permutation(y)
        p = cross_val_predict(model("logistic", numbers, labels), x, z, cv=folds, method="predict_proba")[
            :, 1
        ]
        null.append(roc_auc_score(z, p))
    null = np.array(null)
    out["chance_95th"] = float(np.quantile(null, 0.95))
    out["p_logistic"] = float((1 + (null >= out["logistic"]).sum()) / (1 + shuffles))
    # The trees get their own (smaller, slower to fit) shuffled-label null.
    tree_null = []
    for _ in range(tree_shuffles):
        z = rng.permutation(y)
        p = cross_val_predict(model("boosted trees", numbers, labels), x, z, cv=folds, method="predict_proba")
        tree_null.append(roc_auc_score(z, p[:, 1]))
    out["chance_95th_trees"] = float(np.quantile(tree_null, 0.95))
    out["p_trees"] = float((1 + (np.array(tree_null) >= out["boosted trees"]).sum()) / (1 + tree_shuffles))
    return out


def compare_definitions(d, shuffles=100):
    flags = {name: spec["make"](d) for name, spec in DEFINITIONS.items()}
    spend = d["amount"]  # the latest order: used by no definition, so not circular
    out = {}
    for name, flag in flags.items():
        spec = DEFINITIONS[name]
        loyal, rest = spend[flag], spend[~flag]
        out[name] = {
            "rule": spec["rule"],
            "share": float(flag.mean()),
            "order_amount_loyal": float(loyal.mean()),
            "order_amount_rest": float(rest.mean()),
            "order_amount_correlation": float(np.corrcoef(flag, spend)[0, 1]),
            "share_women": float(d.loc[flag, "gender"].eq("Female").mean()),
            "share_discounted": float(d.loc[flag, "discount"].mean()),
            "predictable_from_profile": predictability(
                d, flag, spec["uses"] + spec.get("leaks", []), shuffles
            ),
        }
    # What C looks like if the columns that fix the discount are left in: the leak, for the record.
    c = DEFINITIONS["C. Full-price regular"]
    leaky = predictability(d, flags["C. Full-price regular"], c["uses"], shuffles=0, tree_shuffles=0)
    out["C. Full-price regular"]["auc_with_subscriber_and_gender"] = leaky["logistic"]
    names = list(flags)
    out["agreement_kappa"] = {
        f"{a} vs {b}": float(cohen_kappa_score(flags[a], flags[b]))
        for i, a in enumerate(names)
        for b in names[i + 1 :]
    }
    return out
