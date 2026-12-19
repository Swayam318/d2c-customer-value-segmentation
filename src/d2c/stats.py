"""Checks that a difference between groups is larger than chance."""

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import SEED


def bh(p):
    """Benjamini-Hochberg adjusted p-values, for many comparisons at once."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(p)
    out[order] = np.minimum(adjusted, 1)
    return out


def spread(values, codes, sizes):
    """Spread of the group means around the overall mean, weighted by group size."""
    means = np.bincount(codes, values, len(sizes)) / sizes
    return float(np.sqrt(np.average((means - values.mean()) ** 2, weights=sizes)))


def permutation_test(values, groups, draws=2000, seed=SEED):
    """How often shuffling the group labels gives group means at least this far apart."""
    values = np.asarray(values, float)
    codes, _ = pd.factorize(np.asarray(groups))
    sizes = np.bincount(codes)
    seen = spread(values, codes, sizes)
    rng = np.random.default_rng(seed)
    null = np.array([spread(values, rng.permutation(codes), sizes) for _ in range(draws)])
    return {
        "spread": seen,
        "chance_spread": float(np.median(null)),
        "p": float((1 + (null >= seen).sum()) / (1 + draws)),
    }


def group_table(d, by, value, draws=2000):
    """Mean of `value` in each group, with a 95% interval, and a test of whether groups differ at all."""
    g = d.groupby(by)[value]
    out = pd.DataFrame({"customers": g.size(), "mean": g.mean(), "sd": g.std()})
    out["low"] = out["mean"] - 1.96 * out["sd"] / np.sqrt(out["customers"])
    out["high"] = out["mean"] + 1.96 * out["sd"] / np.sqrt(out["customers"])
    test = permutation_test(d[value], d[by], draws)
    return out.drop(columns="sd"), test


def shrink(mean, n, overall, between_var, within_var):
    """Pull small groups towards the overall mean (empirical Bayes), so that chance highs fade."""
    weight = between_var / (between_var + within_var / n)
    return overall + weight * (mean - overall)


def wilson(share, n, z=1.96):
    """95% Wilson interval for a share: stays inside 0-1 and behaves at small shares."""
    share, n = np.asarray(share, float), np.asarray(n, float)
    centre = (share + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z * np.sqrt(share * (1 - share) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return centre - half, centre + half


def gap_interval(a, b, draws=2000, seed=SEED):
    """Difference in means a - b with a 95% bootstrap interval."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    boot = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(draws)]
    low, high = np.quantile(boot, [0.025, 0.975])
    return {"gap": float(a.mean() - b.mean()), "low": float(low), "high": float(high)}


def detectable_gap(sd, n1, n2, alpha=0.05, power=0.8):
    """Smallest difference in means between groups of n1 and n2 that a two-sided test at `alpha`
    finds with the given power. Anything smaller can go unseen, so 'not significant' is not 'none'."""
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return float(z * sd * np.sqrt(1 / n1 + 1 / n2))
