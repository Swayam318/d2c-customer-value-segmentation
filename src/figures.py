"""Figures for the report, the README and the dashboard previews. Static images: direct labels and
axes stand in for a table view."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from d2c.config import FIGURES

BLUE, ORANGE, GREY, INK, SOFT = "#257de0", "#f47230", "#b4b4b4", "#191919", "#666666"
TIER_ORDER = ["Top", "High", "Middle", "Low"]
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.edgecolor": SOFT,
        "axes.labelcolor": INK,
        "xtick.color": SOFT,
        "ytick.color": SOFT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
    }
)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)


def pyramid(sql):
    t = sql["q2_value_tiers"].set_index("value_tier").loc[TIER_ORDER]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for i, (tier, row) in enumerate(t.iterrows()):
        width = row["pct_of_order_value"]
        ax.barh(i, width, left=-width / 2, color=BLUE, height=0.82, edgecolor="white", linewidth=2)
        ax.text(-19, i, tier, ha="right", va="center", color=INK, fontsize=10, weight="bold")
        ax.text(
            19,
            i,
            f"{int(row['customers']):,} customers, {row['pct_of_order_value']:.0f}% of the value, ${row['avg_order']:.0f} an order",
            va="center",
            color=SOFT,
            fontsize=9,
        )
    ax.set_ylim(len(t) - 0.5, -0.5)
    ax.set_xlim(-24, 62)
    ax.axis("off")
    ax.set_title(
        "Customer pyramid: share of the latest orders' value by tier\n"
        "(tiers rank order amount and history, so higher tiers spend more by construction)",
        fontsize=10,
    )
    save(fig, "pyramid.png")


def promo_vs_loyalty(d):
    g = d.assign(sub=np.where(d["subscriber"], "subscribers", "others")).groupby(["value_tier", "sub"])
    t = g.agg(
        n=("discount", "size"), promo=("discount", "mean"), loyal=("deep_history", "mean")
    ).reset_index()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for sub, color in (("subscribers", ORANGE), ("others", BLUE)):
        s = t[t["sub"] == sub]
        err = 1.96 * np.sqrt(s["loyal"] * (1 - s["loyal"]) / s["n"])
        ax.errorbar(
            100 * s["promo"],
            100 * s["loyal"],
            yerr=100 * err,
            fmt="o",
            ms=8,
            color=color,
            ecolor=GREY,
            capsize=0,
            label=sub,
        )
        for _, r in s.iterrows():
            ax.annotate(
                f"{r['value_tier']}",
                (100 * r["promo"], 100 * r["loyal"]),
                xytext=(7, -3),
                textcoords="offset points",
                fontsize=8,
                color=INK,
            )
    ax.axhline(100 * d["deep_history"].mean(), color=GREY, lw=1, ls="--")
    ax.set(
        xlabel="Promo dependency: share whose latest order was discounted (%)",
        ylabel="Loyal: 38+ previous purchases (%)",
        xlim=(-5, 105),
    )
    ax.legend(frameon=False, loc="upper center")
    ax.set_title("Promo dependency against loyalty, by segment")
    save(fig, "promo_vs_loyalty.png")


def geography(states, d):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    n = np.linspace(states["customers"].min() - 5, states["customers"].max() + 5, 50)
    for a, col, overall, sd, label, scale in (
        (ax[0], "avg_order", d["amount"].mean(), d["amount"].std(), "Average order ($)", 1),
        (ax[1], "men_discounted", None, None, "Men discounted on latest order (%)", 100),
    ):
        if col == "men_discounted":
            men = d[d["gender"].eq("Male")]
            overall, sd, sizes = men["discount"].mean(), men["discount"].std(), states["men"]
            nn = np.linspace(sizes.min() - 3, sizes.max() + 3, 50)
        else:
            sizes, nn = states["customers"], n
        band = 1.96 * sd / np.sqrt(nn)
        a.fill_between(
            nn,
            scale * (overall - band),
            scale * (overall + band),
            color=GREY,
            alpha=0.35,
            lw=0,
            label="95% range from chance alone",
        )
        a.axhline(scale * overall, color=SOFT, lw=1)
        a.scatter(
            sizes,
            scale * states[col],
            s=22,
            color=BLUE,
            edgecolor="white",
            linewidth=1,
            zorder=3,
            label="state",
        )
        far = (np.abs(states[col] - overall) > 1.96 * sd / np.sqrt(sizes)).to_numpy()
        named = (
            set(states.index[far]) | set(states[col].nlargest(2).index) | set(states[col].nsmallest(2).index)
        )
        for state in sorted(named):
            a.annotate(
                state,
                (sizes[state], scale * states.loc[state, col]),
                xytext=(4, 3),
                textcoords="offset points",
                fontsize=8,
                color=INK,
            )
        a.set(xlabel="Customers in the state" if col == "avg_order" else "Men in the state", ylabel=label)
        outside = int((np.abs(states[col] - overall) > 1.96 * sd / np.sqrt(sizes)).sum())
        a.set_title(
            f"{'Average order' if col == 'avg_order' else 'Discount use'}: {outside} of {len(states)} states outside\n"
            f"the chance range; about {0.05 * len(states):.1f} would be by luck alone",
            fontsize=10,
        )
    ax[0].legend(frameon=False, fontsize=8, loc="upper right")
    save(fig, "geography.png")


def category_funnel(sql):
    t = sql["q6b_category_funnel"].set_index("category")
    fig, ax = plt.subplots(figsize=(7, 3.2))
    parts = (
        ("pct_short_history", "12 or fewer purchases", GREY),
        ("pct_middle_history", "13-37", "#8fbcef"),
        ("pct_loyal", "38+ (loyal)", BLUE),
    )
    left = np.zeros(len(t))
    for col, label, color in parts:
        ax.barh(t.index, t[col], left=left, color=color, edgecolor="white", linewidth=2, label=label)
        for i, (v, l0) in enumerate(zip(t[col], left)):
            ax.text(
                l0 + v / 2,
                i,
                f"{v:.0f}%",
                ha="center",
                va="center",
                fontsize=8,
                color=INK if color != BLUE else "white",
            )
        left += t[col].to_numpy()
    ax.set(xlim=(0, 100), xlabel="Share of the category's customers (%)")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.25), fontsize=8)
    ax.set_title("Category funnel: purchase history by category")
    save(fig, "category_funnel.png")


def loyalty_tests(out):
    comp = out["loyalty"]["comparison"]
    names = [k for k in comp if k[:2] in ("A.", "B.", "C.")]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    for i, name in enumerate(names):
        p = comp[name]["predictable_from_profile"]
        ax.barh(i, p["logistic"] - 0.5, left=0.5, color=BLUE, height=0.5, edgecolor="white")
        ax.plot([0.5, p["chance_95th"]], [i, i], color=GREY, lw=6, alpha=0.6, solid_capstyle="butt")
        ax.text(
            max(p["logistic"], p["chance_95th"]) + 0.005,
            i,
            f"AUC {p['logistic']:.3f}",
            va="center",
            fontsize=8,
            color=INK,
        )
    ax.set_yticks(range(len(names)), names)
    ax.invert_yaxis()
    ax.set(xlim=(0.45, 0.8), xlabel="Cross-validated AUC predicting the label from the rest of the profile")
    ax.axvline(0.5, color=SOFT, lw=1)
    ax.set_title(
        "Can the rest of the profile predict each label?\nBlue: model, grey: what chance alone reaches",
        fontsize=10,
    )
    save(fig, "loyalty_tests.png")


def clusters(out):
    s = out["segments"]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ks = [int(k) for k in s["silhouette_by_k"]]
    ax.plot(ks, list(s["silhouette_by_k"].values()), marker="o", color=BLUE, lw=2, label="all inputs")
    ax.plot(
        [int(k) for k in s["numbers_only"]["silhouette_by_k"]],
        list(s["numbers_only"]["silhouette_by_k"].values()),
        marker="o",
        color=ORANGE,
        lw=2,
        label="numbers only",
    )
    ax.axhline(
        s["numbers_only"]["silhouette_shuffled_data"],
        color=GREY,
        lw=1.5,
        ls="--",
        label="numbers, shuffled (no structure)",
    )
    ax.set(xlabel="Number of K-Means clusters", ylabel="Silhouette")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title(
        "K-Means: with yes/no columns the subscriber split dominates;\n"
        "on the numbers alone it barely beats shuffled data",
        fontsize=10,
    )
    save(fig, "clusters.png")


def draw_all(d, out, sql, states, labels):
    pyramid(sql)
    promo_vs_loyalty(d)
    geography(states, d)
    category_funnel(sql)
    loyalty_tests(out)
    clusters(out)
