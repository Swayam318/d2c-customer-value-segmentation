"""Step 4. Build reports/report.pdf (the full report with the playbook) and
reports/executive_summary.pdf (one page) from results/metrics.json."""

import json

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from d2c.config import FIGURES, REPORTS, RESULTS

H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=22, spaceAfter=6)
H2 = ParagraphStyle(
    "h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16, spaceBefore=9, spaceAfter=4, keepWithNext=1
)
B = ParagraphStyle("b", fontName="Helvetica", fontSize=9.8, leading=14, spaceAfter=5)
S = ParagraphStyle("s", parent=B, fontSize=9, leading=12.4, spaceAfter=4)
CELL = ParagraphStyle("c", fontName="Helvetica", fontSize=8.4, leading=10.5)
HEAD = ParagraphStyle("ch", parent=CELL, fontName="Helvetica-Bold")


def pc(v, k=0):
    return f"{v:.{k}%}"


def usd(v):
    return f"${v:,.0f}"


def table(rows, widths):
    t = Table(
        [[Paragraph(str(c), HEAD if i == 0 else CELL) for c in r] for i, r in enumerate(rows)],
        colWidths=[w * mm for w in widths],
        hAlign="LEFT",
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return KeepTogether([t, Spacer(1, 6)])


def img(name, w):
    iw, ih = ImageReader(str(FIGURES / name)).getSize()
    return Image(str(FIGURES / name), width=w * mm, height=w * mm * ih / iw)


def facts():
    m = json.load(open(RESULTS / "metrics.json"))
    loyal = m["loyalty"]["comparison"]
    return m, loyal, {k: v for k, v in loyal.items() if k[:2] in ("A.", "B.", "C.")}


def answer(m):
    """The one-paragraph answer to the brief's central question."""
    p, dv = m["promo"], m["discounted_vs_full_price"]
    return (
        f"<b>The data cannot show that the brand is building loyalty, or that it depends on promotions.</b> "
        f"{pc(p['discounted_share'])} of revenue came on discounted orders, yet customers whose latest order was discounted look the same as "
        f"those who paid full price: {dv['previous_purchases']['discounted']:.1f} previous purchases against {dv['previous_purchases']['full_price']:.1f}, "
        f"and ${dv['amount']['discounted']:.2f} an order against ${dv['amount']['full_price']:.2f}. "
        f"Of {m['comparisons']['count']} comparisons between customer groups, none is larger than chance once the number of comparisons is allowed for. "
        "So the question cannot be settled from this table; it can be settled by a controlled test, which the playbook sets out."
    )


def summary_page(m, loyal, defs):
    s, ic, a = m["sunset"], m["ideal_customer"], m["audit"]
    top = next(t for t in m["value_tiers"] if t["value_tier"] == "Top")
    return [
        Paragraph("Executive summary: is the brand building loyalty, or buying sales with discounts?", H1),
        Paragraph(answer(m), B),
        Paragraph(
            f"<b>Value is spread, not concentrated.</b> The Top tier ({top['customers']:,} customers, 20%) brings {top['pct_of_revenue']:.0f}% of revenue. "
            f"Discount use is {min(t['pct_discounted'] for t in m['value_tiers']):.0f}-{max(t['pct_discounted'] for t in m['value_tiers']):.0f}% in every tier, "
            "so the best customers are discounted as often as anyone.",
            B,
        ),
        Paragraph(
            f"<b>Loyalty, defined three ways.</b> We chose purchase history (38+ previous purchases, {pc(defs['A. Purchase history']['share'])} of customers): "
            "it counts what customers actually did. Stated buying cadence is unrelated to it, and 'full-price regular' mostly picks out women, "
            f"who never received a discount ({pc(defs['C. Full-price regular']['share_women'])} of that group are women).",
            B,
        ),
        Paragraph(
            f"<b>No region, state or category stands out.</b> State averages ({m['geography']['customers_per_state'][0]}-{m['geography']['customers_per_state'][1]} customers each) "
            f"swing by chance; {len(m['geography']['states_outside_chance_range_avg_order'])} of 50 lie outside the chance range for spend, about the "
            f"{m['geography']['states_expected_outside_by_luck']:.1f} expected by luck. Every category has about the same mix of new and long-standing customers.",
            B,
        ),
        Paragraph("Recommendations", H2),
        Paragraph(
            f"<b>1. Test, do not cut.</b> Stop discounts for a random half of the {s['customers']} loyal customers who were discounted "
            f"({pc(s['share_of_revenue'])} of revenue) for three months, and compare repeat purchases and gross profit with the other half. "
            f"At a 20% discount and 40% margin the brand can lose up to {pc(s['break_even_order_loss']['depth 20%, margin 40%'])} of their orders before ending the discount costs money. "
            f"Trade-off: the group is small, so the test only detects a fall of {s['holdout']['smallest_detectable_drop_at_50pct'] * 100:.0f} points or more in a 50% repeat rate.",
            B,
        ),
        Paragraph(
            "<b>2. Decide by scenario.</b> If repeat purchases hold, roll the sunset out to High-tier discount users next. If they fall by more than "
            "the break-even, keep the discount for loyal customers and redesign it as a reward for reaching a purchase milestone instead.",
            B,
        ),
        Paragraph(
            f"<b>3. Target by behaviour, not demographics.</b> Top-tier customers order ${ic['numbers']['amount']['top']:.0f} a time (others ${ic['numbers']['amount']['rest']:.0f}) "
            f"and about {ic['numbers']['orders_a_year']['top']:.0f} times a year (others {ic['numbers']['orders_a_year']['rest']:.0f}), but their age, gender, region, "
            "category and payment mix match everyone else. Marketing cannot find more of them by demographic targeting; it should move new customers towards "
            "frequent, larger orders and track who gets there.",
            B,
        ),
        Paragraph(
            f"<b>4. Fix the data first.</b> Record the order date and discount size for every order, not one row per customer. "
            f"The table has {a['customers']:,} customers with one order each, discount and promo code are the same column, and "
            "women never received a discount or subscription, so the effect of a discount cannot be separated from gender.",
            B,
        ),
    ]


def body(m, loyal, defs):
    a, p, seg, s, ic, g = (
        m["audit"],
        m["promo"],
        m["segments"],
        m["sunset"],
        m["ideal_customer"],
        m["geography"],
    )
    cs = pd.read_csv(RESULTS / "sql" / "q6_category_season.csv")
    f = [
        Paragraph("Decoding customer value: a retention strategy for a D2C fashion brand", H1),
        Paragraph(answer(m), B),
    ]
    f += [
        Paragraph("1. The data, and what it can show", H2),
        Paragraph(
            f"{a['customers']:,} customers in {a['states']} states, one row each, describing their latest purchase: item, amount (${a['amount_range'][0]}-${a['amount_range'][1]}), "
            f"season, rating, subscription, shipping, discount, number of previous purchases ({a['previous_purchases_range'][0]}-{a['previous_purchases_range'][1]}) "
            "and a stated buying frequency. There are no dates, so no churn can be measured; 'loyalty' has to be built from the purchase count and the stated frequency.",
            B,
        ),
        Paragraph(
            "<b>Built-in rules limit what can be learned.</b> "
            f"Discount and promo code are identical on every row, so they count as one signal. Women ({pc(a['share_women'])} of customers) never received a discount or a subscription; "
            f"every subscriber received a discount. The file lists all discounted customers first. The numbers barely relate to each other: the largest correlation between "
            f"age, amount, rating, previous purchases and frequency is {a['largest_numeric_correlation']:.3f}. "
            f"{a['missing_ratings']} ratings are missing and kept as unknown; 'Bi-Weekly' is merged with 'Fortnightly' and 'Every 3 Months' with 'Quarterly'. "
            f"{a['store_pickup_orders']} orders were 'Store Pickup', although the brand has no stores. This looks like a practice dataset, and the findings below are what it supports.",
            B,
        ),
        Paragraph("2. Customer metrics", H2),
        table(
            [
                ["Metric", "How it is built", "Question it answers"],
                *[[k.replace("_", " "), v["how"], v["why"]] for k, v in m["metrics_defined"].items()],
            ],
            [32, 70, 72],
        ),
        Paragraph("3. Loyalty: three competing definitions", H2),
        Paragraph(
            "The brief asks for at least two definitions, tested and argued. We tested three, on three grounds: do the signals of loyalty move together "
            "(internal consistency); does the label go with higher spend on the latest order, which no definition uses (correlation with revenue); and can the rest "
            "of the profile predict it, in 5-fold cross-validation against labels shuffled 200 times (predictive logic).",
            B,
        ),
        table(
            [
                [
                    "Definition",
                    "Rule",
                    "Share",
                    "Order $: loyal / rest",
                    "Women",
                    "AUC from profile (chance 95th)",
                ],
                *[
                    [
                        k,
                        v["rule"],
                        pc(v["share"]),
                        f"{v['order_amount_loyal']:.2f} / {v['order_amount_rest']:.2f}",
                        pc(v["share_women"]),
                        f"{v['predictable_from_profile']['logistic']:.3f} ({v['predictable_from_profile']['chance_95th']:.3f})",
                    ]
                    for k, v in defs.items()
                ],
            ],
            [30, 48, 13, 28, 17, 38],
        ),
        img("loyalty_tests.png", 150),
        Paragraph(
            f"<b>The signals do not move together.</b> Apart from one built-in rule (subscribers always discounted, correlation {-m['loyalty']['signals_agree']['largest']:.2f} with paying full price), "
            f"previous purchases, frequency, subscription, rating and paying full price are unrelated (mean absolute correlation {m['loyalty']['signals_agree']['mean_abs']:.3f}). "
            f"The definitions disagree with each other: agreement (kappa) between A and B is {loyal['agreement_kappa']['A. Purchase history vs B. Buying cadence']:.2f}. "
            "None goes with higher spend.",
            B,
        ),
        Paragraph(
            "<b>We choose A, purchase history.</b> It counts purchases customers actually made, where B rests on a stated frequency band. "
            f"C looks predictable (AUC {defs['C. Full-price regular']['predictable_from_profile']['logistic']:.2f}), but only because women and non-subscribers are never discounted: "
            f"{pc(defs['C. Full-price regular']['share_women'])} of C are women against {pc(a['share_women'])} of all customers. It measures the discount rule, not loyalty. "
            f"A is only just above chance (AUC {defs['A. Purchase history']['predictable_from_profile']['logistic']:.3f}): today's profile barely tells who has a long history.",
            B,
        ),
        Paragraph("4. Segments: value tiers and clusters", H2),
        img("pyramid.png", 140),
        Paragraph(
            "Value tiers rank customers on order amount, previous purchases and orders a year together, so tiers differ on those by design. "
            f"<b>The weights matter.</b> With random weights, a median of {pc(seg['weights']['median_kept'])} of today's Top customers stay Top "
            f"(worst 5%: {pc(seg['weights']['worst_5pct_kept'])}); ranking by order amount alone keeps {pc(seg['weights']['single_part']['amount only'])}. "
            "Because the three parts are unrelated, any tiering is a choice of what to value, which the brand should make on purpose.",
            B,
        ),
        Paragraph(
            f"<b>K-Means finds no natural groups.</b> On all inputs the best split is {seg['chosen_k']} clusters of {seg['cluster_sizes'][0]:,} and {seg['cluster_sizes'][1]:,}: "
            f"subscribers against the rest, a yes/no column. Their agreement with the value tiers is {seg['tiers_vs_clusters_ari']:.3f} (0 means none). "
            f"On the numbers alone, the separation (silhouette {max(seg['numbers_only']['silhouette_by_k'].values()):.3f}) is close to that of shuffled data with no structure "
            f"({seg['numbers_only']['silhouette_shuffled_data']:.3f}). We keep the percentile tiers: they are simple, stable and say what they measure.",
            B,
        ),
        img("clusters.png", 130),
        Paragraph("5. Promotions", H2),
        Paragraph(
            f"Revenue on the latest orders was {usd(p['total_revenue'])}; {usd(p['discounted_revenue'])} ({pc(p['discounted_share'])}) came on discounted orders. "
            "That is discounted revenue, not lost margin: the data records whether a discount was given, not how much. "
            f"If discounts averaged 10%, 20% or 30%, they cost {usd(p['discount_cost']['10%'])}, {usd(p['discount_cost']['20%'])} or {usd(p['discount_cost']['30%'])}, "
            f"which is {pc(p['discount_cost_share_of_gross_profit']['depth 10%, margin 60%'])} to {pc(p['discount_cost_share_of_gross_profit']['depth 30%, margin 40%'])} "
            "of gross profit for gross margins of 40-60%.",
            B,
        ),
        img("promo_vs_loyalty.png", 140),
        Paragraph(
            "Within every tier, subscribers (all discounted) and other customers (about one in five discounted) are equally loyal. Discounts are not tied to loyalty either way.",
            B,
        ),
        Paragraph("6. Geography", H2),
        img("geography.png", 165),
        Paragraph(
            f"Each state has {g['customers_per_state'][0]}-{g['customers_per_state'][1]} customers. Raw state averages range from ${g['raw_range_avg_order'][0]:.2f} to ${g['raw_range_avg_order'][1]:.2f} an order "
            f"and {pc(g['raw_range_men_discounted'][0])} to {pc(g['raw_range_men_discounted'][1])} of men discounted. "
            f"{len(g['states_outside_chance_range_avg_order'])} states lie outside the 95% chance range for spend ({', '.join(g['states_outside_chance_range_avg_order'])}) "
            f"and {len(g['states_outside_chance_range_men_discounted'])} for discount use, about the {g['states_expected_outside_by_luck']:.1f} expected by luck. "
            f"Pulling each state towards the average by its size leaves ${g['shrunk_range_avg_order'][0]:.2f}-${g['shrunk_range_avg_order'][1]:.2f}. "
            f"The old 'opportunity states' ({', '.join(g['top_5_states_raw'][:3])}) still top the raw ranking, but after allowing for chance no state's average order is more than "
            f"${g['shrunk_range_avg_order'][1] - p['total_revenue'] / a['customers']:.2f} above the overall ${p['total_revenue'] / a['customers']:.2f}, and discount use is the same in every state. Regions differ by under $2 an order.",
            B,
        ),
        Paragraph("7. Categories and seasons", H2),
        img("category_funnel.png", 130),
        Paragraph(
            "If some categories brought in new customers and others kept old ones, their purchase histories would differ. They do not: each category has about a quarter of "
            "customers with 12 or fewer previous purchases and a quarter with 38 or more. "
            f"Season and category together (16 groups) average {cs['avg_previous_purchases'].min():.1f} to {cs['avg_previous_purchases'].max():.1f} previous purchases, "
            f"on groups of {cs['customers'].min()} to {cs['customers'].max()} customers.",
            B,
        ),
        Paragraph("8. Is any difference real?", H2),
        Paragraph(
            f"We ran {m['comparisons']['count']} comparisons (10 groupings by purchase history, order amount and loyalty, and discount use among men by 8 groupings), each "
            f"against 2,000 shuffles of the labels. {m['comparisons']['below_005_raw']} were below p = 0.05, about what {m['comparisons']['count']} tries give by luck; "
            f"after the Benjamini-Hochberg correction, {m['comparisons']['below_005_adjusted']} remain. The smallest: "
            + "; ".join(
                f"{r['measure']} by {r['grouping']} (p = {r['p']:.3f}, adjusted {r['p_adjusted']:.2f})"
                for r in m["comparisons"]["smallest"][:3]
            )
            + ". Full list: results/comparisons.csv.",
            B,
        ),
        Paragraph("9. Retention playbook", H2),
        Paragraph("<b>A. Promotional sunset plan</b>", B),
        table(
            [
                ["Item", "Plan"],
                [
                    "Segment",
                    f"{s['segment']}: {s['customers']} customers, {pc(s['share_of_customers'])} of customers and {pc(s['share_of_revenue'])} of revenue; {pc(s['share_subscribers'])} are subscribers.",
                ],
                [
                    "Why them",
                    "They already buy often and have long histories, so they are the customers most likely to keep buying at full price, and discounting them costs the most if they would. The data cannot show whether they would: discounted and full-price customers look alike, so the plan is a test.",
                ],
                [
                    "Trigger",
                    "A customer reaches 38 previous purchases while still receiving discounts. Customers who cross the line later join the test as they do.",
                ],
                [
                    "Rollout",
                    "Weeks 1-2: randomly split the segment in half; one half stops receiving discount codes, the other carries on. Months 1-3: run, with no other change to either half. Month 4: compare. If repeat purchases hold, extend the sunset to High-tier discount users (a larger group, so a sharper test); if not, stop and keep the discount for loyal customers as a milestone reward.",
                ],
                [
                    "Metric",
                    "Repeat-purchase rate in 90 days and gross profit per customer, sunset half against the other half. Guardrails: subscription cancellations and complaints.",
                ],
                [
                    "Margin impact",
                    f"On their latest orders the discount cost {usd(s['discount_cost_by_depth']['10%'])}-{usd(s['discount_cost_by_depth']['30%'])} (10-30% depth). Ending it pays if fewer than {pc(s['break_even_order_loss']['depth 10%, margin 60%'])}-{pc(s['break_even_order_loss']['depth 30%, margin 40%'])} of their orders are lost (the share is the discount depth divided by the gross margin).",
                ],
                [
                    "Trade-off",
                    f"Some loyal customers may leave or buy less. Every subscriber received a discount, so the discount may be part of what subscribers think they pay for. With {s['holdout']['customers_per_group']} customers per half, only a fall of {s['holdout']['smallest_detectable_drop_at_50pct'] * 100:.0f} points or more in a 50% repeat rate can be detected (80% power); a 5-point fall needs {s['holdout']['needed_per_group']['base 50%, drop 5%']:,} per half.",
                ],
            ],
            [26, 148],
        ),
        Paragraph("<b>B. Ideal customer profile</b>", B),
        Paragraph(
            f"Built from all {ic['customers']} Top-tier customers, with no sample. They order ${ic['numbers']['amount']['top']:.0f} a time against ${ic['numbers']['amount']['rest']:.0f}, have "
            f"{ic['numbers']['previous_purchases']['top']:.0f} previous purchases against {ic['numbers']['previous_purchases']['rest']:.0f}, and buy about "
            f"{ic['numbers']['orders_a_year']['top']:.0f} times a year against {ic['numbers']['orders_a_year']['rest']:.0f}: these define the tier. Everything else matches the rest: average age "
            f"{ic['numbers']['age']['top']:.0f} against {ic['numbers']['age']['rest']:.0f}, rating {ic['numbers']['rating']['top']:.2f} against {ic['numbers']['rating']['rest']:.2f}, and for gender, age band, category, "
            "payment, shipping, subscription, satisfaction, region, season and size the largest gap is "
            f"{max(v['largest_gap_points'] for v in ic['attributes'].values()):.1f} points, none beyond chance (smallest adjusted p = {min(v['p_adjusted'] for v in ic['attributes'].values()):.2f}).",
            B,
        ),
        Paragraph(
            "<b>For marketing:</b> the ideal customer is defined by behaviour (larger orders, about every two weeks, a long record), not by who they are. "
            "Demographic targeting will not find more of them in this data. Acquire broadly, then move new customers towards frequent, larger orders "
            "(reorder reminders, bundles above the median order) and measure who gets there within six months.",
            B,
        ),
        Paragraph("10. Limits", H2),
        Paragraph(
            "One order per customer and no dates: purchase counts and stated frequency stand in for retention. Discount depth and costs are unknown, so margins are ranges under stated assumptions. "
            "Because women never received a discount, any comparison of discounted and full-price customers is also a comparison of men and a mix of men and women; "
            f"among men alone, discounted and full-price customers still match ({m['discounted_vs_full_price']['previous_purchases']['discounted']:.1f} against {m['discounted_vs_full_price']['previous_purchases']['full_price_men']:.1f} previous purchases, ${m['discounted_vs_full_price']['amount']['discounted']:.2f} against ${m['discounted_vs_full_price']['amount']['full_price_men']:.2f} an order). "
            "The dataset appears to be synthetic, so these findings describe it, not a real brand.",
            B,
        ),
    ]
    return f


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    m, loyal, defs = facts()
    doc = dict(pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm, topMargin=13 * mm, bottomMargin=13 * mm)
    SimpleDocTemplate(str(REPORTS / "executive_summary.pdf"), **doc).build(summary_page(m, loyal, defs))
    SimpleDocTemplate(str(REPORTS / "report.pdf"), **doc).build(body(m, loyal, defs))
    print("saved executive_summary.pdf and report.pdf")


if __name__ == "__main__":
    main()
