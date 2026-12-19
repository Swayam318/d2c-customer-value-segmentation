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


def caveat(m):
    a = m["audit"]
    return Paragraph(
        "<b>Read this first.</b> This is a practice dataset, almost certainly synthetic: order amounts and purchase counts look evenly "
        f"random (uniformity tests p = {a['uniform_test_p_amount']:.2f} and {a['uniform_test_p_previous_purchases']:.2f}) and the numeric columns are unrelated "
        f"(largest correlation {a['largest_numeric_correlation']:.2f}). The analysis shows the method a real brand would use; "
        "its findings describe this table, not a real business.",
        S,
    )


def answer(m):
    """The one-paragraph answer to the brief's central question."""
    p, t = m["promo"], m["discount_test"]
    pp, am = t["previous_purchases"]["men"], t["amount"]["men"]
    return (
        f"<b>The data cannot show that the brand is building loyalty, or that it depends on promotions.</b> "
        f"{pc(p['discounted_share'])} of the value of customers' latest orders came with a discount, which simply matches the {pc(p['share_of_customers_discounted'])} of customers discounted. "
        "Customers whose latest order was discounted look like those who paid full price. Among men (women were never discounted), "
        f"the discounted differ by {pp['gap']:+.1f} previous purchases (95% interval {pp['low']:+.1f} to {pp['high']:+.1f}) and by {am['gap']:+.2f} dollars an order "
        f"({am['low']:+.2f} to {am['high']:+.2f}): any real difference is small. Of {m['comparisons']['count']} comparisons between customer groups, "
        "none is larger than chance once the number of comparisons is allowed for. So the question cannot be settled from this table; "
        "a controlled test can settle it, and the playbook sets one out."
    )


def summary_page(m, loyal, defs):
    s, ic, a, h = m["sunset"], m["ideal_customer"], m["audit"], m["sunset"]["holdout"]
    top = next(t for t in m["value_tiers"] if t["value_tier"] == "Top")
    disc = [t["pct_discounted"] for t in m["value_tiers"]]
    return [
        Paragraph("Executive summary: is the brand building loyalty, or buying sales with discounts?", H1),
        caveat(m),
        Paragraph(answer(m), B),
        Paragraph(
            f"<b>Value is spread, not concentrated.</b> The Top tier ({top['customers']:,} customers, 20%) accounts for {top['pct_of_order_value']:.0f}% of the latest orders' value, "
            "partly by construction, since the tier ranks order amount. "
            f"Discount use is {min(disc):.0f}-{max(disc):.0f}% in every tier, so the best customers are discounted as often as anyone.",
            B,
        ),
        Paragraph(
            f"<b>Loyalty, defined three ways.</b> We use purchase history (38+ previous purchases, the top quarter, {pc(defs['A. Purchase history']['share'])} of customers) "
            "because it records what customers did. Stated buying frequency contradicts it "
            f"({a['stated_annually_but_40_or_more_previous']} customers say 'annually' yet have 40+ purchases), and 'full-price regular' only restates the discount rule. "
            "No outcome such as future purchases exists to validate any definition, so the choice is reasoned, not proven.",
            B,
        ),
        Paragraph(
            f"<b>No region, state or category stands out, within what the data can detect.</b> {len(m['geography']['states_outside_chance_range_avg_order'])} of 50 states lie outside "
            f"the chance range for spend, about the {m['geography']['states_expected_outside_by_luck']:.1f} expected by luck; a typical state would need to differ by about "
            f"${m['geography']['detectable_gap_avg_order_one_state']:.0f} an order to be detected reliably.",
            B,
        ),
        Paragraph("Recommendations", H2),
        Paragraph(
            f"<b>1. Test, do not cut.</b> Stop discounts for a random half of the {s['customers']} long-history customers who were discounted "
            f"({pc(s['share_of_order_value'])} of the value), randomising separately among subscribers and others, for three months. "
            "Primary measure: gross profit per customer; the test also asks whether repeat buying fell by less than the break-even margin (non-inferiority), "
            "the fall at which ending the discount starts to lose money. "
            f"At a 20% discount and 40% margin, ending it pays unless more than {pc(s['break_even_order_loss']['depth 20%, margin 40%'])} of their orders are lost. "
            f"Trade-off: with {h['customers_per_group']} per half, only a margin of about {h['tightest_margin']['base 50%'] * 100:.0f} points in a 50% repeat rate can be established "
            f"({h['break_even_cases_this_test_can_establish']} of 6 break-even scenarios; sizes are for the repeat rate, as gross profit's spread is unknown); "
            f"widening to the {h['wider_customers']} discounted customers with 25+ purchases tightens it to {h['wider_tightest_margin_at_50pct'] * 100:.0f}.",
            B,
        ),
        Paragraph(
            "<b>2. Decide by scenario.</b> If repeat buying holds within the margin, extend the sunset to High-tier discount users. If it falls further, "
            "keep the discount for long-history customers and redesign it as a reward for reaching a purchase milestone.",
            B,
        ),
        Paragraph(
            f"<b>3. Do not target by demographics.</b> Top-tier customers differ from the rest on order amount and history by construction. On everything else they match: "
            f"the largest gap in gender, age, region, category, payment or other attributes is {max(v['largest_gap_points'] for v in ic['attributes'].values()):.1f} points, "
            f"below the {ic['detectable_gap_points_at_50pct']:.0f} points this comparison can detect, and none survives the chance check. Acquire broadly, then move customers "
            "towards larger, repeated orders.",
            B,
        ),
        Paragraph(
            "<b>4. Fix the data first.</b> Record each order with its date and discount depth. Today the table has one order per customer, discount and promo code are the same column, "
            "women never received a discount or subscription, and stated frequency contradicts purchase counts, so neither the effect of a discount nor true buying frequency can be measured.",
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
    h, t = s["holdout"], m["discount_test"]
    cs = pd.read_csv(RESULTS / "sql" / "q6_category_season.csv")
    w = seg["weights"]
    f = [
        Paragraph("Decoding customer value: a retention strategy for a D2C fashion brand", H1),
        caveat(m),
        Paragraph(answer(m), B),
    ]
    f += [
        Paragraph("1. The data, and what it can show", H2),
        Paragraph(
            f"{a['customers']:,} customers in {a['states']} states, one row each, describing their latest purchase: item, amount (${a['amount_range'][0]}-${a['amount_range'][1]}), "
            f"season, rating, subscription, shipping, discount, number of previous purchases ({a['previous_purchases_range'][0]}-{a['previous_purchases_range'][1]}) "
            "and a stated buying frequency. There are no dates, so no churn can be measured, and money figures are the value of one latest order per customer: "
            "a snapshot, not revenue over a period.",
            B,
        ),
        Paragraph(
            "<b>Built-in rules limit what can be learned.</b> "
            f"Discount and promo code are identical on every row. Women ({pc(a['share_women'])} of customers) never received a discount or a subscription; "
            f"every subscriber received a discount. The file lists all discounted customers first. The numbers are unrelated (largest correlation {a['largest_numeric_correlation']:.3f}) "
            f"and look evenly random. <b>Stated frequency contradicts purchase history:</b> {a['stated_weekly_but_5_or_fewer_previous']} customers say they buy weekly but have 5 or fewer purchases, "
            f"{a['stated_annually_but_40_or_more_previous']} say annually but have 40 or more, and the two correlate at {a['frequency_vs_history_correlation']:.3f}. "
            "So stated frequency is kept as an answer to a question, never as a measure of value. "
            f"{a['missing_ratings']} ratings are missing and kept as unknown; 'Bi-Weekly' is merged with 'Fortnightly' and 'Every 3 Months' with 'Quarterly'. "
            f"{a['store_pickup_orders']} orders were 'Store Pickup', although the brand has no stores.",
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
            "The brief asks for at least two definitions, tested and argued. We tested three: do the signals of loyalty move together "
            "(internal consistency); does the label go with higher spend on the latest order, which no definition uses; and can the rest of the profile predict it "
            "(5-fold cross-validated AUC against shuffled labels), leaving out every column that defines the label or fixes it by rule. The last test checks "
            "whether a definition merely restates another column; it cannot show that a definition measures loyalty. That would need an outcome, such as later purchases, "
            "which this table does not have.",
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
            f"A and B disagree (kappa {loyal['agreement_kappa']['A. Purchase history vs B. Buying cadence']:.2f}). None goes with higher spend.",
            B,
        ),
        Paragraph(
            "<b>We choose A, purchase history, on what it measures.</b> It counts purchases customers made; B rests on a stated frequency that contradicts those counts. "
            f"C depends on the discount, which gender and subscription fix by rule: with those columns left in, C looks predictable (AUC {defs['C. Full-price regular']['auc_with_subscriber_and_gender']:.2f}); "
            f"with them left out, it is at chance ({defs['C. Full-price regular']['predictable_from_profile']['logistic']:.3f}). {pc(defs['C. Full-price regular']['share_women'])} of C are women. "
            f"A is slightly above chance (AUC {defs['A. Purchase history']['predictable_from_profile']['logistic']:.3f}, p = {defs['A. Purchase history']['predictable_from_profile']['p_logistic']:.3f}; "
            f"boosted trees {defs['A. Purchase history']['predictable_from_profile']['boosted trees']:.3f} against their own chance level {defs['A. Purchase history']['predictable_from_profile']['chance_95th_trees']:.3f}): "
            "a weak link to the profile, nothing a brand could target. The cut-off of 38 is simply the top quarter of this column; a brand should set its own from real purchase data.",
            B,
        ),
        Paragraph("4. Segments: value tiers and clusters", H2),
        img("pyramid.png", 140),
        Paragraph(
            "Value tiers rank customers on order amount and previous purchases together, so tiers differ on those two by construction. "
            "Stated frequency is left out because it contradicts purchase history; adding it as a third equal part would move "
            f"{pc(1 - w['with_stated_frequency_added'])} of Top customers out of the tier. <b>The weights matter.</b> With random weights for the two parts, a median of "
            f"{pc(w['median_kept'])} of Top customers stay Top (worst 5%: {pc(w['worst_5pct_kept'])}); ranking by amount alone keeps {pc(w['single_part']['amount only'])}. "
            "The two parts are unrelated, so the tiering is a choice of what to value, which the brand should make on purpose.",
            B,
        ),
        Paragraph(
            f"<b>K-Means adds little here, as expected.</b> With the yes/no columns included, standardised binary columns dominate the distances, so the best split "
            f"({seg['chosen_k']} clusters of {seg['cluster_sizes'][0]:,} and {seg['cluster_sizes'][1]:,}) is subscribers against the rest, unrelated to the tiers "
            f"(agreement {seg['tiers_vs_clusters_ari']:.3f}). On the numbers alone the best of 2-12 clusters is {seg['numbers_only']['best_k']}, with silhouette "
            f"{max(seg['numbers_only']['silhouette_by_k'].values()):.3f} against {seg['numbers_only']['silhouette_shuffled_data']:.3f} for shuffled data: barely any structure. "
            "We keep the percentile tiers: simple, and they say what they measure.",
            B,
        ),
        img("clusters.png", 130),
        Paragraph("5. Promotions", H2),
        Paragraph(
            f"The latest orders were worth {usd(p['total_value'])}; {usd(p['discounted_value'])} ({pc(p['discounted_share'])}) came with a discount. That share matches the "
            f"{pc(p['share_of_customers_discounted'])} of customers discounted, because discounted and full-price orders are the same size, so it says nothing about dependence. "
            "The data records whether a discount was given, not how much. "
            f"If discounts averaged 10%, 20% or 30%, they cost {usd(p['discount_cost']['10%'])}, {usd(p['discount_cost']['20%'])} or {usd(p['discount_cost']['30%'])} on these orders, "
            f"{pc(p['discount_cost_share_of_gross_profit']['depth 10%, margin 60%'])} to {pc(p['discount_cost_share_of_gross_profit']['depth 30%, margin 40%'])} "
            "of their gross profit at margins of 40-60%.",
            B,
        ),
        img("promo_vs_loyalty.png", 140),
        Paragraph(
            "Within every tier, subscribers (all discounted) and other customers (about one in five discounted) are equally likely to have long histories (95% Wilson intervals overlap). "
            "Formally, discounted against full-price customers: "
            + "; ".join(
                f"{label}, {who} {t[k][who]['gap']:+.2f} ({t[k][who]['low']:+.2f} to {t[k][who]['high']:+.2f}, p = {t[k][who]['p']:.2f})"
                for k, label in (("previous_purchases", "previous purchases"), ("amount", "order $"))
                for who in ("all", "men")
            )
            + ". The intervals are narrow, so any real link between discounts and loyalty is small.",
            B,
        ),
        Paragraph("6. Geography", H2),
        img("geography.png", 165),
        Paragraph(
            f"Each state has {g['customers_per_state'][0]}-{g['customers_per_state'][1]} customers and {g['men_per_state'][0]}-{g['men_per_state'][1]} men. "
            f"Raw averages range from ${g['raw_range_avg_order'][0]:.2f} to ${g['raw_range_avg_order'][1]:.2f} an order and {pc(g['raw_range_men_discounted'][0])} to "
            f"{pc(g['raw_range_men_discounted'][1])} of men discounted. {len(g['states_outside_chance_range_avg_order'])} states lie outside the 95% chance range for spend "
            f"({', '.join(g['states_outside_chance_range_avg_order'])}) and {len(g['states_outside_chance_range_men_discounted'])} for discount use "
            f"({', '.join(g['states_outside_chance_range_men_discounted'])}), about the {g['states_expected_outside_by_luck']:.1f} per test expected by luck. "
            f"Pulling each state towards the average by its size leaves ${g['shrunk_range_avg_order'][0]:.2f}-${g['shrunk_range_avg_order'][1]:.2f}. "
            "For men's discount use, states vary no more than chance would give (the estimated spread between states is zero), so the same adjustment pulls every state to the overall rate. "
            "That is not proof the states are identical: "
            f"a typical state would need to differ by about ${g['detectable_gap_avg_order_one_state']:.0f} an order, or {g['detectable_gap_men_discounted_one_state'] * 100:.0f} points of discount use, "
            f"to be detected reliably. The old 'opportunity states' ({', '.join(g['top_5_states_raw'][:3])}) top the raw ranking, but nothing here separates them from luck.",
            B,
        ),
        Paragraph("7. Categories and seasons", H2),
        img("category_funnel.png", 130),
        Paragraph(
            "If some categories brought in new customers and others kept old ones, their purchase histories would differ. Each category has about a quarter of "
            "customers with 12 or fewer previous purchases and a quarter with 38 or more. "
            f"Season and category together (16 groups of {cs['customers'].min()}-{cs['customers'].max()} customers) average {cs['avg_previous_purchases'].min():.1f} to "
            f"{cs['avg_previous_purchases'].max():.1f} previous purchases.",
            B,
        ),
        Paragraph("8. Is any difference real?", H2),
        Paragraph(
            f"We ran {m['comparisons']['count']} comparisons: 11 groupings (including discounted against full price) by purchase history, order amount and share with a long history, "
            f"and discount use among men by 8 groupings, each against 2,000 shuffles of the labels. {m['comparisons']['below_005_raw']} were below p = 0.05, about what "
            f"{m['comparisons']['count']} tries give by luck; after the Benjamini-Hochberg correction, {m['comparisons']['below_005_adjusted']} remain. The smallest: "
            + "; ".join(
                f"{r['measure']} by {r['grouping']} (p = {r['p']:.3f}, adjusted {r['p_adjusted']:.2f})"
                for r in m["comparisons"]["smallest"][:3]
            )
            + ". The discounted against full-price rows in this set use all customers, so they mix the discount with gender; the men-only comparison that the "
            "headline relies on is reported separately in section 5, outside this corrected set. 'No significant difference' means no difference large enough to detect; sections 5, 6 and 9 give how large that is. Full list: results/comparisons.csv.",
            B,
        ),
        Paragraph("9. Retention playbook", H2),
        Paragraph("<b>A. Promotional sunset plan</b>", B),
        table(
            [
                ["Item", "Plan"],
                [
                    "Segment",
                    f"{s['segment']}: {s['customers']} customers, {pc(s['share_of_customers'])} of customers and {pc(s['share_of_order_value'])} of the latest orders' value; {pc(s['share_subscribers'])} are subscribers.",
                ],
                [
                    "Why them",
                    "They have long histories, so they are the customers most likely to keep buying at full price, and discounting them costs the most if they would. The data cannot show whether they would, so the plan is a test.",
                ],
                [
                    "Trigger",
                    "A customer enters the top quarter of purchase history (38+ purchases here; the brand should set the line from its own data) while still receiving discounts.",
                ],
                [
                    "Rollout",
                    "Weeks 1-2: randomly split the segment in half, separately among subscribers and others, since a subscriber's discount is part of the subscription; one half stops receiving discounts. Months 1-3: run with no other change. Month 4: compare. If repeat buying holds within the margin, extend to High-tier discount users; if not, keep the discount as a milestone reward.",
                ],
                [
                    "Metric",
                    "Primary: gross profit per customer over 90 days, which captures both lower discount cost and any lost orders. Secondary: 90-day repeat-purchase rate, tested for non-inferiority (one-sided: did it fall by less than the margin?). "
                    "The margin comes from the break-even rule: orders can fall by up to discount depth / gross margin before ending the discount costs money, so at a 50% repeat rate the margin is half that share "
                    f"({min(h['margin_from_break_even_at_50pct'].values()) * 100:.1f}-{max(h['margin_from_break_even_at_50pct'].values()) * 100:.1f} points across the depth and margin scenarios). "
                    "The sample sizes below are for the repeat rate; power for gross profit needs its spread across customers, which only the brand's own order data can give. "
                    "Guardrails: subscription cancellations and complaints.",
                ],
                [
                    "Margin impact",
                    f"On their latest orders the discount cost {usd(s['discount_cost_by_depth']['10%'])}-{usd(s['discount_cost_by_depth']['30%'])} (10-30% depth). Ending it pays unless more than {pc(s['break_even_order_loss']['depth 10%, margin 60%'])}-{pc(s['break_even_order_loss']['depth 30%, margin 40%'])} of their orders are lost (discount depth divided by gross margin).",
                ],
                [
                    "Trade-off",
                    f"Some customers may leave or buy less, and subscribers may see the discount as part of what they pay for. The baseline repeat rate is unknown: at 50%, {h['customers_per_group']} per half can only establish a margin of {h['tightest_margin']['base 50%'] * 100:.1f} points; "
                    f"at the {h['baseline_implied_by_stated_frequency']:.0%} implied by stated frequency (which is unreliable), {h['tightest_margin'][next(k for k in h['tightest_margin'] if k != 'base 50%')] * 100:.1f}. "
                    f"That covers {h['break_even_cases_this_test_can_establish']} of the 6 break-even scenarios; the tightest ({min(h['margin_from_break_even_at_50pct'].values()) * 100:.1f} points) needs {h['needed_per_group_tightest_break_even']:,} per half. Widening to the {h['wider_customers']} discounted customers with 25+ purchases tightens the margin to {h['wider_tightest_margin_at_50pct'] * 100:.1f} points.",
                ],
            ],
            [26, 148],
        ),
        Paragraph("<b>B. Ideal customer profile</b>", B),
        Paragraph(
            f"Built from all {ic['customers']} Top-tier customers, with no sample. They order ${ic['numbers']['amount']['top']:.0f} a time against ${ic['numbers']['amount']['rest']:.0f} "
            f"and have {ic['numbers']['previous_purchases']['top']:.0f} previous purchases against {ic['numbers']['previous_purchases']['rest']:.0f}, but this is true by construction: "
            "the tier is built from those two columns. The finding is the negative one. "
            f"Stated frequency ({ic['numbers']['orders_a_year']['top']:.1f} against {ic['numbers']['orders_a_year']['rest']:.1f} orders a year), age ({ic['numbers']['age']['top']:.0f} against {ic['numbers']['age']['rest']:.0f}), "
            f"rating ({ic['numbers']['rating']['top']:.2f} against {ic['numbers']['rating']['rest']:.2f}), and gender, age band, category, payment, shipping, subscription, satisfaction, region, "
            f"season and size all match: the largest gap is {max(v['largest_gap_points'] for v in ic['attributes'].values()):.1f} points, none survives the chance check "
            f"(smallest adjusted p = {min(v['p_adjusted'] for v in ic['attributes'].values()):.2f}). This comparison would reliably detect gaps of about "
            f"{ic['detectable_gap_points_at_50pct']:.0f} points, so smaller demographic differences could exist unseen.",
            B,
        ),
        Paragraph(
            "<b>For marketing:</b> demographic targeting will not find more Top customers in this data. Acquire broadly, then move customers towards larger, repeated orders "
            "(reorder reminders, bundles above the median order) and measure who gets there within six months.",
            B,
        ),
        Paragraph("10. Limits", H2),
        Paragraph(
            "One order per customer and no dates: purchase counts stand in for retention, and money figures are a snapshot of latest orders. Discount depth and costs are unknown, "
            "so margins are ranges under stated assumptions. Women never received a discount, so discounted against full price is also men against a mix; the comparison is "
            "repeated among men alone (section 5). No outcome exists to validate a loyalty definition. Tests that find nothing are reported with the size of difference they could detect. "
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
