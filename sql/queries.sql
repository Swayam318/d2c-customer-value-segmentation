-- Segmentation queries for the brand's five key questions and the three scope questions.
-- The data is a practice dataset, almost certainly synthetic: results illustrate the method.
-- Table `customers`: one row per customer, cleaned, with the engineered features (src/d2c/features.py).
-- Loyal means definition A: 38 or more previous purchases (column deep_history).
-- Each query starts with "-- name: <file name>"; src/run_sql.py runs them and saves the results.

-- name: q1_loyal_vs_discount_buyers
-- Key question 1: who is genuinely loyal, and who buys only with a discount?
SELECT
    CASE WHEN deep_history = 1 THEN 'Loyal (38+ purchases)' ELSE 'Not yet loyal' END AS loyalty,
    CASE WHEN discount = 1 THEN 'Discounted' ELSE 'Full price' END AS latest_order,
    COUNT(*) AS customers,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM customers), 1) AS pct_of_customers,
    ROUND(AVG(amount), 2) AS avg_order,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(AVG(orders_a_year), 1) AS avg_orders_a_year,
    ROUND(100.0 * AVG(subscriber), 1) AS pct_subscribers,
    ROUND(100.0 * AVG(gender = 'Female'), 1) AS pct_women
FROM customers
GROUP BY loyalty, latest_order
ORDER BY loyalty, latest_order;

-- name: q2_value_tiers
-- Key question 2 and scope 1: what separates high-value customers from low-value ones?
-- The tiers are built from order amount and previous purchases, so those two differ by construction;
-- the other columns show whether anything else comes with value.
SELECT
    value_tier,
    COUNT(*) AS customers,
    ROUND(SUM(amount), 0) AS order_value,
    ROUND(100.0 * SUM(amount) / (SELECT SUM(amount) FROM customers), 1) AS pct_of_order_value,
    ROUND(AVG(amount), 2) AS avg_order,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(AVG(orders_a_year), 1) AS avg_orders_a_year,
    ROUND(100.0 * AVG(discount), 1) AS pct_discounted,
    ROUND(100.0 * AVG(subscriber), 1) AS pct_subscribers,
    ROUND(AVG(age), 1) AS avg_age,
    ROUND(100.0 * AVG(satisfaction = 'Satisfied'), 1) AS pct_satisfied
FROM customers
GROUP BY value_tier
ORDER BY CASE value_tier WHEN 'Top' THEN 1 WHEN 'High' THEN 2 WHEN 'Middle' THEN 3 ELSE 4 END;

-- name: q2b_repeat_by_profile
-- Scope 1: which profiles show the strongest repeat purchase behaviour?
SELECT
    gender,
    CASE WHEN age < 30 THEN '18-29' WHEN age < 45 THEN '30-44' WHEN age < 60 THEN '45-59' ELSE '60-70' END AS age_band,
    CASE WHEN subscriber = 1 THEN 'Subscriber' ELSE 'Not subscribed' END AS subscription,
    COUNT(*) AS customers,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(100.0 * AVG(deep_history), 1) AS pct_loyal,
    ROUND(AVG(orders_a_year), 1) AS avg_orders_a_year
FROM customers
GROUP BY gender, age_band, subscription
ORDER BY avg_previous_purchases DESC;

-- name: q3_states
-- Key question 3 and scope 3: where is demand organic (full price) and where discount-driven?
SELECT
    state,
    region,
    COUNT(*) AS customers,
    ROUND(AVG(amount), 2) AS avg_order,
    ROUND(100.0 * AVG(discount), 1) AS pct_discounted,
    ROUND(100.0 * SUM(discount * (gender = 'Male')) / NULLIF(SUM(gender = 'Male'), 0), 1) AS pct_men_discounted,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(100.0 * AVG(deep_history), 1) AS pct_loyal
FROM customers
GROUP BY state, region
ORDER BY avg_order DESC;

-- name: q3b_regions
SELECT
    region,
    COUNT(*) AS customers,
    ROUND(AVG(amount), 2) AS avg_order,
    ROUND(100.0 * AVG(discount), 1) AS pct_discounted,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(100.0 * AVG(deep_history), 1) AS pct_loyal,
    ROUND(100.0 * AVG(category = 'Clothing'), 1) AS pct_clothing,
    ROUND(100.0 * AVG(category = 'Accessories'), 1) AS pct_accessories
FROM customers
GROUP BY region
ORDER BY region;

-- name: q4_value_on_discount
-- Key question 4: how much of the latest orders' value came with a discount, segment by segment?
-- One latest order per customer: a snapshot of order value, not revenue over a period.
SELECT
    value_tier,
    CASE WHEN deep_history = 1 THEN 'Loyal' ELSE 'Not yet loyal' END AS loyalty,
    COUNT(*) AS customers,
    SUM(discount) AS discounted_customers,
    ROUND(SUM(CASE WHEN discount = 1 THEN amount ELSE 0 END), 0) AS discounted_value,
    ROUND(SUM(amount), 0) AS order_value,
    ROUND(100.0 * SUM(CASE WHEN discount = 1 THEN amount ELSE 0 END) / SUM(amount), 1) AS pct_value_discounted
FROM customers
GROUP BY value_tier, loyalty
ORDER BY CASE value_tier WHEN 'Top' THEN 1 WHEN 'High' THEN 2 WHEN 'Middle' THEN 3 ELSE 4 END, loyalty;

-- name: q5_ideal_customer_profile
-- Key question 5: what do Top-tier customers look like next to everyone else? Every customer is
-- used (no sample, no LIMIT). Each row is one value of one attribute.
WITH labelled AS (
    SELECT *,
        CASE WHEN value_tier = 'Top' THEN 1 ELSE 0 END AS top,
        CASE WHEN age < 30 THEN '18-29' WHEN age < 45 THEN '30-44' WHEN age < 60 THEN '45-59' ELSE '60-70' END AS age_band,
        CASE WHEN subscriber = 1 THEN 'Subscriber' ELSE 'Not subscribed' END AS subscription
    FROM customers
),
long AS (
    SELECT 'gender' AS attribute, gender AS value, top FROM labelled
    UNION ALL SELECT 'age band', age_band, top FROM labelled
    UNION ALL SELECT 'category', category, top FROM labelled
    UNION ALL SELECT 'payment', payment, top FROM labelled
    UNION ALL SELECT 'shipping', shipping, top FROM labelled
    UNION ALL SELECT 'subscription', subscription, top FROM labelled
    UNION ALL SELECT 'satisfaction', satisfaction, top FROM labelled
    UNION ALL SELECT 'region', region, top FROM labelled
    UNION ALL SELECT 'season', season, top FROM labelled
)
SELECT
    attribute,
    value,
    SUM(top) AS top_customers,
    ROUND(100.0 * SUM(top) / (SELECT COUNT(*) FROM labelled WHERE top = 1), 1) AS pct_of_top,
    ROUND(100.0 * SUM(1 - top) / (SELECT COUNT(*) FROM labelled WHERE top = 0), 1) AS pct_of_rest
FROM long
GROUP BY attribute, value
ORDER BY attribute, pct_of_top DESC;

-- name: q6_category_season
-- Scope 2: which seasons and categories go with short purchase histories, and which with long ones?
-- Short history: 12 or fewer previous purchases (the bottom quarter).
SELECT
    category,
    season,
    COUNT(*) AS customers,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(100.0 * AVG(previous_purchases <= 12), 1) AS pct_short_history,
    ROUND(100.0 * AVG(deep_history), 1) AS pct_loyal,
    ROUND(AVG(amount), 2) AS avg_order
FROM customers
GROUP BY category, season
ORDER BY category, season;

-- name: q6b_category_funnel
SELECT
    category,
    COUNT(*) AS customers,
    ROUND(100.0 * AVG(previous_purchases <= 12), 1) AS pct_short_history,
    ROUND(100.0 * AVG(previous_purchases > 12 AND previous_purchases < 38), 1) AS pct_middle_history,
    ROUND(100.0 * AVG(deep_history), 1) AS pct_loyal,
    ROUND(AVG(previous_purchases), 1) AS avg_previous_purchases,
    ROUND(100.0 * AVG(discount), 1) AS pct_discounted
FROM customers
GROUP BY category
ORDER BY pct_loyal DESC;
