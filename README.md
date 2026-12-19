# Customer value and promo dependency for a D2C fashion brand

Who are a direct-to-consumer brand's most valuable customers, how much of its sales come with a discount, and how should it cut discounts without losing customers? Python features, a SQL segmentation layer, a four-panel Power BI dashboard and a retention playbook, built for the Decoding club brief "Decoding Customer Value: A SQL-Driven Retention Strategy".

> **Read this first.** The data is a practice dataset, almost certainly synthetic: order amounts and purchase counts look evenly random (uniformity tests p = 0.65 and 0.59), and the numeric columns are unrelated (largest correlation 0.04). This project shows the method a brand would use. Its findings describe this table, not a real business.

**The answer: this data cannot show that the brand is building loyalty, or that it depends on discounts, so the brand should test before cutting.**

- **The discount share is mechanical.** 43% of the value of customers' latest orders came with a discount. That simply matches the 43% of customers who were discounted, because discounted and full-price orders are the same size.
- **Discounted customers look like full-price ones.** Women were never discounted, so the comparison that matters is among men. There, discounted customers differ by +0.1 previous purchases (95% interval −1.0 to +1.2) and by −$0.70 an order (−$2.70 to +$1.16). Any real difference is small.
- **Nothing beats chance.** Of 41 comparisons between customer groups, none is larger than chance once the number of comparisons is allowed for.

The playbook therefore sets out a randomised test of the discount cut and says what to do under either result.

Read the [report](reports/report.pdf) (with the playbook), the [one-page executive summary](reports/executive_summary.pdf) or the [notebooks](notebooks/). The dashboard is in [dashboard/](dashboard/).

## The data, and what it can show

3,900 customers, one row each, describing their latest purchase: amount ($20-$100), item, category, season, rating, subscription, shipping, payment, discount, number of previous purchases (1-50) and a stated buying frequency. There are no dates, so churn cannot be measured. Every money figure here is the value of one latest order per customer: a snapshot, not revenue over a period.

Built-in rules limit what any analysis can find:

- **Discount and promo code are the same column** on every row, so they count once.
- **Women (32% of customers) never received a discount or a subscription**, and every subscriber received a discount. The effect of a discount cannot be separated from gender, so discounted and full-price customers are also compared among men alone.
- **Stated frequency contradicts purchase history.** 64 customers say they buy weekly but have 5 or fewer purchases, and 116 say "annually" but have 40 or more. The two correlate at 0.005. Stated frequency is therefore used in no score and no money figure.
- **The rest of the file is also odd.** It lists all discounted customers first, and 650 orders are "Store Pickup" although the brand has no stores.

## What was built

| Brief asks for | Here |
|---|---|
| Cleaned data and engineered features, each justified | `src/d2c/data.py`, `src/d2c/features.py`: promo dependency, orders a year (stated), value score and tier, satisfaction flag, deep history. Each has a "how" and a "why" in the report. |
| At least two loyalty definitions, tested, one argued for | Three, tested for internal consistency, link to spend and predictability (`src/d2c/loyalty.py`). |
| SQL segmentation answering the five key questions | `sql/queries.sql`, run in SQLite by `src/run_sql.py`; results in `results/sql/`. |
| Four-panel Power BI founder dashboard | `dashboard/d2c_founder_dashboard.pbip`: customer pyramid, promo dependency against loyalty, geographic opportunity, category funnel. |
| Promotional sunset plan and ideal customer profile | Report section 9. |
| One-page executive summary | `reports/executive_summary.pdf` |

## Results

**Loyalty, three ways.** Each definition was checked on whether the rest of the profile can predict it: 5-fold cross-validated AUC against labels shuffled 200 times, leaving out every column that defines the label or fixes it by rule. This check shows whether a definition merely restates another column. It cannot show that a definition measures loyalty; that would need an outcome, such as later purchases, which the data does not have.

| Definition | Rule | Share | AUC (chance reaches) | Verdict |
|---|---|---|---|---|
| **A. Purchase history** | 38+ previous purchases (the top quarter) | 26% | 0.527 (0.524) | **Chosen** because it counts what customers did. Only slightly above chance (p = 0.045). |
| B. Buying cadence | buys monthly or more often (stated) | 56% | 0.488 (0.520) | Stated, and contradicts purchase history; unrelated to A (kappa −0.02). |
| C. Full-price regular | 25+ purchases and no discount | 29% | 0.498 (0.521) | Restates the discount rule. With subscriber and gender left in, AUC is 0.743; with them out, chance. |

None of the three goes with higher spend on the latest order, which no definition uses. The 38 cut-off is simply this column's top quarter, and a brand should set its own from real purchase data.

![Loyalty definitions](results/figures/loyalty_tests.png)

**Segments.**

- **Value tiers rank customers on order amount and previous purchases.** Higher tiers therefore spend more by construction.
  - The Top 20% account for 28% of the latest orders' value.
  - Discount use is 41-45% in every tier.
  - Stated frequency is left out of the ranking. Adding it would move 35% of Top customers out of the tier.
- **The tiers depend on the weights.** With random weights for the two parts, a median of 75% of Top customers stay Top. The tiering is a choice of what to value.
- **K-Means adds little, as expected.**
  - With the yes/no columns included, they dominate the distances, so the best split is subscribers against the rest. That split has no relation to the tiers.
  - On the numbers alone, the best of 2-12 clusters (k = 10) barely beats shuffled data: silhouette 0.192 against 0.182.

![Customer pyramid](results/figures/pyramid.png)

**Is any difference real?**

- **No group difference survives the chance check.** 41 comparisons were each run against 2,000 shuffles of the labels:
  - purchase history, order amount and long-history share, each by 11 groupings (including discounted against full price);
  - discount use among men, by 8 groupings.

  Three were below p = 0.05, about what chance gives; after the Benjamini-Hochberg correction, none remain. The discounted against full-price rows in this set use all customers, so they mix the discount with gender. The men-only comparison in the answer above is reported separately, outside the corrected set.
- **"Not significant" is not "no difference".** Each null result comes with the size of difference it could have detected.
  - A typical state would need to differ by about $8 an order, or 19 points of discount use, to be detected reliably.
  - Top-tier customers would need to differ from the rest by about 6 points on an attribute.
- **States:**
  - **Spend:** 4 of 50 states lie outside the 95% chance range for average order, against 2.5 expected by luck. These are the orange states on the dashboard map.
  - **Discount use:** 1 state is outside the range.
  - **Adjusted for chance:** state averages shrink to $58.44-$61.51.
- **Categories:** every category has about the same mix of new and long-standing customers.

![Geography](results/figures/geography.png)

**Promotions.**

- **Discounted value:** $99,411 of $233,081 (43%) came with a discount, the same share as the customers discounted. The data records whether a discount was given, not how much.
- **What the discounts cost:** if they averaged 10-30%, they cost $11,000-$43,000 on these orders, which is 8-39% of their gross profit at 40-60% margins.

![Promo dependency against loyalty](results/figures/promo_vs_loyalty.png)

## The playbook in short

**Promotional sunset: test it on long-history customers who are discounted.**

| | |
|---|---|
| **Segment** | 442 customers (11% of the value): 38+ previous purchases and a discount on the latest order. 61% are subscribers. |
| **Trigger** | A customer enters the top quarter of purchase history while still receiving discounts. That is 38+ purchases here; the brand should set the line from its own data. |
| **Rollout** | Randomly stop discounts for half of the segment for three months. Randomise separately among subscribers and others, because a subscriber's discount is part of the subscription. |
| **Metric** | **Primary:** gross profit per customer over 90 days. **Secondary:** 90-day repeat rate, tested one-sided for non-inferiority (did it fall by less than a margin?). The margin comes from the break-even rule: at a 50% repeat rate it is half of discount depth ÷ gross margin, 8.3-37.5 points across the scenarios. The sample sizes are for the repeat rate; power for gross profit needs its spread across customers, which only the brand's own order data can give. **Guardrails:** cancellations and complaints. |
| **Margin** | The discount cost them $2,900-$11,400 on their latest orders. Ending it pays unless more than 17-75% of their orders are lost (discount depth divided by margin). |
| **Trade-off** | The baseline repeat rate is unknown. At 50%, 221 per half can only establish a margin of 11.8 points: enough for 5 of the 6 break-even scenarios. The tightest (8.3 points, at 10% depth and 60% margin) needs 446 per half. Widening the test to the 872 discounted customers with 25+ purchases tightens the margin to 8.4 points. If repeat buying holds, extend the sunset to High-tier discount users; if not, keep the discount as a milestone reward. |

**Ideal customer profile.**

- **The behaviour gaps are true by construction.** Top-tier customers order $84 a time against $54 and have 40 previous purchases against 22, but the tier is built from those two columns.
- **The real finding is the negative one.** Stated frequency (17.6 against 17.4 orders a year), age, rating, gender, region, category, payment, shipping and satisfaction all match the rest. The largest gap is 4.7 points, none survives the chance check, and the test could detect gaps of about 6 points.
- **What that means for marketing:** demographic targeting will not find more Top customers in this data. Acquire broadly, then move customers towards larger, repeated orders.

## The dashboard

`dashboard/` is a Power BI project (PBIP) with four pages, built by `src/build_dashboard.py` from the summary tables in `results/dashboard/`. To open it:

1. Open `dashboard/d2c_founder_dashboard.pbip` in Power BI Desktop.
2. Go to **Transform data > Edit parameters** and set **DataFolder** to the full path of `results/dashboard\` on your machine.
3. Click **Refresh**.
4. The state map on page 3 needs Power BI's map visuals, which are off by default: **File > Options and settings > Options > Global > Security > Map and filled map visuals**, then reopen the file. The scatter chart beside it answers the same question without the map.

Alternatively, run `python src/build_dashboard.py`, which writes your path in for you. The figures above are static versions of the four panels.

## Limitations

- One order per customer and no dates: purchase counts stand in for retention, and money figures are a snapshot of latest orders.
- Discount depth, costs and margins are unknown, so money figures are ranges under stated assumptions.
- Women never received a discount, so the discount comparison is repeated among men alone.
- No outcome exists to validate a loyalty definition, so the choice of A is reasoned, not proven.
- Null results are reported with the smallest difference they could detect. The sunset test can only establish wide margins at this segment size.
- The data appears to be synthetic.

## Get the data

The data is not stored here. It was shared with the club brief: [Google Drive](https://drive.google.com/file/d/1aJUEgbqHj-Rp4KPh2TRe8MtSMcHZ8Lqk/view). Save it as `data/raw/shopping_trends.csv`. It has 3,900 rows and 18 columns; the loader refuses a file with other columns, duplicate customers or unknown answers.

## Run it

Python 3.13.

```
pip install -r requirements.txt
python src/analyse.py            # features, SQL queries, tests, figures and results/metrics.json (about 7 minutes)
python src/report.py             # report and one-page executive summary
python src/build_dashboard.py    # Power BI project, with your local data path
python src/build_notebooks.py    # runs the notebooks
python -m pytest -q              # tests; the ones that need the data are skipped without it
```

**Code:** MIT licence.
