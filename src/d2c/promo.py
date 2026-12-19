"""How much revenue rides on discounts, what they might cost, and how to test removing them."""

import numpy as np
from scipy.stats import norm

DEPTHS = (0.10, 0.20, 0.30)  # assumed discount: the data records whether, not how much
MARGINS = (0.40, 0.60)  # assumed gross margin before discount


def discount_cost(discounted, depth):
    """The amount recorded is taken as the price paid, so the list price was amount / (1 - depth)."""
    return discounted * depth / (1 - depth)


def revenue(d):
    total, discounted = d["amount"].sum(), d.loc[d["discount"], "amount"].sum()
    men = d["gender"].eq("Male")
    out = {
        "total_revenue": float(total),
        "discounted_revenue": float(discounted),
        "discounted_share": float(discounted / total),
        "average_order_discounted": float(d.loc[d["discount"], "amount"].mean()),
        "average_order_full_price": float(d.loc[~d["discount"], "amount"].mean()),
        "average_order_full_price_men": float(d.loc[~d["discount"] & men, "amount"].mean()),
        "discount_cost": {f"{depth:.0%}": float(discount_cost(discounted, depth)) for depth in DEPTHS},
    }
    out["discount_cost_share_of_gross_profit"] = {
        f"depth {depth:.0%}, margin {m:.0%}": float(
            discount_cost(discounted, depth) / ((total + discount_cost(discounted, depth)) * m)
        )
        for depth in DEPTHS
        for m in MARGINS
    }
    return out


def break_even_loss(depth, margin):
    """Share of a segment's orders that could be lost before ending its discount costs money.
    With list price L and gross margin m, a discounted order earns L * (m - depth) and a full-price
    order L * m, so keeping a share s of orders breaks even when s * m = m - depth."""
    return float(min(depth / margin, 1.0))


def sample_size(base, drop, alpha=0.05, power=0.8):
    """Customers per group to detect a fall in a repeat-purchase rate from `base` to `base - drop`."""
    p1, p2 = base, base - drop
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    pbar = (p1 + p2) / 2
    return int(np.ceil((z * np.sqrt(2 * pbar * (1 - pbar))) ** 2 / drop**2))
