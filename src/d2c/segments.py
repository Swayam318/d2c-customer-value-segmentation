"""Percentile tiers against K-Means clusters, and how much the tiers depend on their weights."""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from .config import SEED
from .features import tiers, value_score

CLUSTER_INPUTS = ["age", "amount", "previous_purchases", "orders_a_year", "rating", "discount", "subscriber"]


NUMBERS_ONLY = ["age", "amount", "previous_purchases", "orders_a_year", "rating"]


def cluster_inputs(d, columns=CLUSTER_INPUTS):
    x = d[columns].astype(float)
    return StandardScaler().fit_transform(x.fillna(x.median()))


def choose_k(x, ks=range(2, 9)):  # numbers_only searches further, as its best k sat at the edge
    return {
        k: float(
            silhouette_score(
                x, KMeans(k, n_init=10, random_state=SEED).fit_predict(x), sample_size=2000, random_state=SEED
            )
        )
        for k in ks
    }


def stability(x, k, draws=20):
    """Refit on resampled customers; how well do the clusters agree with the full-data clusters?"""
    rng, full = np.random.default_rng(SEED), KMeans(k, n_init=10, random_state=SEED).fit(x)
    scores = []
    for i in range(draws):
        pick = rng.choice(len(x), len(x), replace=True)
        again = KMeans(k, n_init=10, random_state=i).fit(x[pick])
        scores.append(adjusted_rand_score(full.predict(x), again.predict(x)))
    return float(np.mean(scores)), full


def uniform_silhouette(x, k):
    """The same clustering on data with no structure at all: each column shuffled on its own."""
    rng = np.random.default_rng(SEED)
    z = np.column_stack([rng.permutation(col) for col in x.T])
    return float(
        silhouette_score(
            z, KMeans(k, n_init=10, random_state=SEED).fit_predict(z), sample_size=2000, random_state=SEED
        )
    )


def weight_sensitivity(d, draws=200):
    """Draw random weights for the value score; how many of today's Top customers stay Top?"""
    base = tiers(value_score(d)) == "Top"

    def kept(score):
        return float((base & (tiers(score) == "Top")).sum() / base.sum())

    rng = np.random.default_rng(SEED)
    random = np.array([kept(value_score(d, rng.dirichlet([1, 1]))) for _ in range(draws)])
    return {
        "median_kept": float(np.median(random)),
        "worst_5pct_kept": float(np.quantile(random, 0.05)),
        "single_part": {
            "amount only": kept(value_score(d, (1, 0))),
            "history only": kept(value_score(d, (0, 1))),
        },
        # Adding stated frequency as a third, equal part: how much it reshuffles the Top tier.
        "with_stated_frequency_added": kept(
            value_score(d, parts=["amount", "previous_purchases", "orders_a_year"])
        ),
    }


def numbers_only(d):
    """Without the yes/no columns, is there any grouping in the numbers themselves?"""
    x = cluster_inputs(d, NUMBERS_ONLY)
    silhouettes = choose_k(x, range(2, 13))
    k = max(silhouettes, key=silhouettes.get)
    return {"silhouette_by_k": silhouettes, "best_k": k, "silhouette_shuffled_data": uniform_silhouette(x, k)}


def segment(d):
    x = cluster_inputs(d)
    silhouettes = choose_k(x)
    k = max(silhouettes, key=silhouettes.get)
    agree, fit = stability(x, k)
    labels = fit.predict(x)
    centres = d.assign(cluster=labels).groupby("cluster")[CLUSTER_INPUTS].mean()
    return {
        "silhouette_by_k": silhouettes,
        "chosen_k": k,
        "silhouette_shuffled_data": uniform_silhouette(x, k),
        "stability_ari": agree,
        "tiers_vs_clusters_ari": float(adjusted_rand_score(d["value_tier"], labels)),
        "cluster_sizes": np.bincount(labels).tolist(),
        "cluster_centres": centres.round(3).to_dict("index"),
        "numbers_only": numbers_only(d),
        "weights": weight_sensitivity(d),
    }, labels
