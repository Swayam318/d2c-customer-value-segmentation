"""How much of the latest orders' value came with a discount, what discounts might cost, and how to
test removing them. "Value" here is the sum of one latest order per customer, a snapshot, not
revenue over a period."""

import numpy as np
from scipy.stats import norm

DEPTHS = (0.10, 0.20, 0.30)  # assumed discount: the data records whether, not how much
MARGINS = (0.40, 0.60)  # assumed gross margin before discount


def discount_cost(discounted, depth):
    """The amount recorded is taken as the price paid, so the list price was amount / (1 - depth)."""
    return discounted * depth / (1 - depth)


def order_value(d):
    total, discounted = d["amount"].sum(), d.loc[d["discount"], "amount"].sum()
    men = d["gender"].eq("Male")
    out = {
        "total_value": float(total),
        "discounted_value": float(discounted),
        "discounted_share": float(discounted / total),
        # Order sizes are the same with and without a discount, so this matches the share of customers.
        "share_of_customers_discounted": float(d["discount"].mean()),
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


def noninferiority_size(base, margin, alpha=0.05, power=0.8):
    """Customers per group for a one-sided non-inferiority test: if ending the discount truly changes
    nothing, show with the given power that the repeat rate fell by less than `margin`."""
    z = norm.ppf(1 - alpha) + norm.ppf(power)
    return int(np.ceil(z**2 * 2 * base * (1 - base) / margin**2))


def smallest_margin(base, per_group, alpha=0.05, power=0.8):
    """The tightest non-inferiority margin a test with `per_group` customers per group can establish."""
    z = norm.ppf(1 - alpha) + norm.ppf(power)
    return float(z * np.sqrt(2 * base * (1 - base) / per_group))


def sample_size(base, drop, alpha=0.05, power=0.8):
    """Customers per group to detect a fall in a repeat-purchase rate from `base` to `base - drop`."""
    p1, p2 = base, base - drop
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    pbar = (p1 + p2) / 2
    return int(np.ceil((z * np.sqrt(2 * pbar * (1 - pbar))) ** 2 / drop**2))
