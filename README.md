# Customer value and promo dependency for a D2C fashion brand

Who are a direct-to-consumer brand's most valuable customers, how much of its revenue rides on discounts, and how should it cut discounts without losing sales? Python features, a SQL segmentation layer, a four-panel Power BI dashboard and a retention playbook, built for the Decoding club brief "Decoding Customer Value: A SQL-Driven Retention Strategy".

**The answer: this data cannot show that the brand is building loyalty, or that it depends on discounts, so the brand should test before cutting.** 43% of revenue came on discounted orders. Yet customers whose latest order was discounted look like those who paid full price: 25.7 against 25.1 previous purchases, and $59.28 against $60.13 an order. Of 37 comparisons between customer groups, none is larger than chance once the number of comparisons is allowed for. The playbook therefore sets out a randomised test of the discount cut, and says what to do under either result.

Read the [report](reports/report.pdf) (with the playbook), the [one-page executive summary](reports/executive_summary.pdf) or the [notebooks](notebooks/). The dashboard is in [dashboard/](dashboard/).

## The data, and what it can show

3,900 customers, one row each, describing their latest purchase: amount ($20-$100), item, category, season, rating, subscription, shipping, payment, discount, number of previous purchases (1-50) and a stated buying frequency. There are no dates, so churn cannot be measured, and loyalty has to be built from the purchase count and the stated frequency.

Built-in rules limit what any analysis can find:

- **Discount and promo code are the same column** on every row, so they count once.
- **Women (32% of customers) never received a discount or a subscription**, and every subscriber received a discount. The effect of a discount cannot be separated from gender, so discounted and full-price customers are also compared among men alone.
- **The numbers barely relate to each other:** the largest correlation between age, amount, rating, previous purchases and frequency is 0.04.
- The file lists all discounted customers first, and 650 orders are "Store Pickup" although the brand has no stores. It looks like a practice dataset; the findings describe it, not a real brand.

## What was built

| Brief asks for | Here |
|---|---|
| Cleaned data and engineered features, each justified | `src/d2c/data.py`, `src/d2c/features.py`: promo dependency, orders a year, estimated yearly spend, value score and tier, satisfaction flag, deep history. Each has a "how" and a "why" in the report. |
| At least two loyalty definitions, tested, one argued for | Three, tested for internal consistency, link to spend and predictability (`src/d2c/loyalty.py`). |
| SQL segmentation answering the five key questions | `sql/queries.sql`, run in SQLite by `src/run_sql.py`; results in `results/sql/`. |
| Four-panel Power BI founder dashboard | `dashboard/d2c_founder_dashboard.pbip`: customer pyramid, promo dependency against loyalty, geographic opportunity, category funnel. |
| Promotional sunset plan and ideal customer profile | Report section 9. |
| One-page executive summary | `reports/executive_summary.pdf` |

## Results

**Loyalty, three ways.** Each definition was tested on whether the rest of the profile can predict it (5-fold cross-validated AUC, against labels shuffled 200 times):

| Definition | Rule | Share | AUC (chance reaches) | Verdict |
|---|---|---|---|---|
| **A. Purchase history** | 38+ previous purchases | 26% | 0.527 (0.524) | **Chosen**: counts what customers did; barely predictable |
| B. Buying cadence | buys monthly or more often | 56% | 0.488 (0.520) | Stated, not observed; unrelated to A (kappa −0.02) |
| C. Full-price regular | 25+ purchases and no discount | 29% | 0.743 (0.517) | Looks predictable only because women are never discounted: 54% of C are women |

None of the three goes with higher spend on the latest order, which no definition uses.

![Loyalty definitions](results/figures/loyalty_tests.png)

**Segments.**

- **Value tiers** rank customers on order amount, history and cadence. The Top 20% bring 27% of revenue, and discount use is 41-45% in every tier.
- **The tiers depend on the weights.** With random weights, a median of 70% of Top customers stay Top. Because the three parts are unrelated, any tiering is a choice of what to value.
- **K-Means finds no natural groups.** The best split is subscribers against the rest, a yes/no column, which has no agreement with the tiers (ARI 0.001). On the numbers alone, the clusters separate no better than shuffled data does.

![Customer pyramid](results/figures/pyramid.png)

**Is any difference real?**

- **No group difference survives the chance check.** 37 comparisons were each run against 2,000 shuffles: purchase history, order amount and loyalty by 10 groupings, plus discount use among men by 8. Three were below p = 0.05, about what chance gives; after the Benjamini-Hochberg correction, none remain.
- **States:** 4 of 50 lie outside the 95% chance range for spend, against 2.5 expected by luck.
  - Allowing for chance, no state's average order is more than $1.74 above the overall $59.76.
  - Discount use is the same in every state.
- **Categories:** every category has about the same mix of new and long-standing customers.

![Geography](results/figures/geography.png)

**Promotions.**

- **Discounted revenue:** $99,411 of $233,081 (43%) came on discounted orders. That is discounted revenue, not lost margin, because the data records whether a discount was given, not how much.
- **What the discounts cost:** if they averaged 10-30%, they cost $11,000-$43,000, which is 8-39% of gross profit at 40-60% margins.

![Promo dependency against loyalty](results/figures/promo_vs_loyalty.png)

## The playbook in short

**Promotional sunset: test it on loyal customers who are discounted.**

| | |
|---|---|
| **Segment** | 442 customers (11% of revenue): 38+ previous purchases and a discount on the latest order. 61% are subscribers. |
| **Trigger** | A customer reaches 38 purchases while still receiving discounts. |
| **Rollout** | Randomly stop discounts for half of them for three months, keeping the other half as they are. |
| **Metric** | 90-day repeat-purchase rate and gross profit per customer. Guardrails: cancellations and complaints. |
| **Margin** | The discount cost them $2,900-$11,400 on their latest orders. Ending it pays if fewer than 17-75% of their orders are lost (discount depth divided by margin). |
| **Trade-off** | Subscribers may see the discount as part of what they pay for. With 221 per half, only a fall of 13.5 points or more in a 50% repeat rate can be detected; a 5-point fall needs 1,566 per half. If repeat purchases hold, extend the test to High-tier discount users. If not, keep the discount as a milestone reward. |

**Ideal customer profile.**

- **Behaviour defines it.** Top-tier customers order $79 a time against $55, about 31 times a year against 14, and have 37 previous purchases against 22.
- **Who they are does not.** Their age, gender, region, category, payment, shipping and satisfaction match everyone else: the largest gap is 4.6 points, and none is beyond chance.
- **What that means for marketing:** demographic targeting will not find more of them. Acquire broadly, then move new customers towards frequent, larger orders.

## The dashboard

`dashboard/` is a Power BI project (PBIP) with four pages, built by `src/build_dashboard.py` from the summary tables in `results/dashboard/`. To open it:

1. Open `dashboard/d2c_founder_dashboard.pbip` in Power BI Desktop.
2. Go to **Transform data > Edit parameters** and set **DataFolder** to the full path of `results/dashboard\` on your machine.
3. Click **Refresh**.
4. The state map on page 3 needs Power BI's map visuals, which are off by default: **File > Options and settings > Options > Global > Security > Map and filled map visuals**, then reopen the file. The scatter chart beside it answers the same question without the map.

Alternatively, run `python src/build_dashboard.py`, which writes your path in for you. The figures above are static versions of the four panels.

## Limitations

- One order per customer and no dates: purchase counts and stated frequency stand in for retention.
- Discount depth, costs and margins are unknown, so money figures are ranges under stated assumptions.
- Women never received a discount, so "discounted against full price" also compares men with a mix of men and women. Among men alone the result is the same (25.7 against 25.6 previous purchases).
- The sunset test can only detect large effects at this segment size.
- The data appears to be synthetic.

## Get the data

The data is not stored here. It was shared with the club brief: [Google Drive](https://drive.google.com/file/d/1aJUEgbqHj-Rp4KPh2TRe8MtSMcHZ8Lqk/view). Save it as `data/raw/shopping_trends.csv`. It has 3,900 rows and 18 columns; the loader refuses a file with other columns, duplicate customers or unknown answers.

## Run it

Python 3.13.

```
pip install -r requirements.txt
python src/analyse.py            # features, SQL queries, tests, figures and results/metrics.json (about 3 minutes)
python src/report.py             # report and one-page executive summary
python src/build_dashboard.py    # Power BI project, with your local data path
python src/build_notebooks.py    # runs the notebooks
python -m pytest -q              # tests; the ones that need the data are skipped without it
```

**Code:** MIT licence.
