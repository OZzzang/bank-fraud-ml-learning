-- @block
SELECT * FROM accounts LIMIT 20;

-- @block
SELECT * FROM customers LIMIT 20;

-- @block
SELECT * FROM merchants LIMIT 20;

-- @block
SELECT * FROM transactions LIMIT 20;

-- @block Exercise 1: spending per category
SELECT m.category, -SUM(t.amount) AS category_spend
FROM transactions t
JOIN merchants m ON t.merchant_id = m.merchant_id
WHERE t.amount < 0
GROUP BY m.category;

-- @block Exercise 2: Customer Total Balance Across All Accounts
SELECT first_name, SUM(amount) AS total_balance
FROM customers
JOIN accounts
    ON customers.customer_id = accounts.customer_id
JOIN transactions
    ON accounts.account_id = transactions.account_id
GROUP BY customers.customer_id, first_name;

-- @block Exercise 3
SELECT first_name, COUNT(account_type) AS num_accounts
FROM customers
LEFT JOIN accounts
    ON customers.customer_id = accounts.customer_id
GROUP BY customers.customer_id, first_name

-- =====================================================================
-- PART 2: Window functions and CTEs
-- =====================================================================

-- @block Window 1: rank customers by total spending
-- GROUP BY gets each customer's total; RANK() then numbers them 1, 2, 3...
SELECT c.customer_id,
       c.first_name,
       -SUM(t.amount) AS total_spend,
       RANK() OVER (ORDER BY -SUM(t.amount) DESC) AS spend_rank   -- biggest spender = 1
FROM transactions t
JOIN accounts a  ON t.account_id = a.account_id
JOIN customers c ON a.customer_id = c.customer_id
WHERE t.amount < 0
GROUP BY c.customer_id, c.first_name
ORDER BY spend_rank;


-- @block Window 2: top 2 merchants in each category
-- PARTITION BY restarts the numbering for each category.
-- The CTE is needed because WHERE can't filter on a window function directly.
WITH merchant_totals AS (
    SELECT m.category,
           m.name,
           -SUM(t.amount) AS total_spend,
           ROW_NUMBER() OVER (
               PARTITION BY m.category             -- a separate 1, 2, 3... for each category
               ORDER BY -SUM(t.amount) DESC        -- biggest merchant first
           ) AS rank_in_category
    FROM transactions t
    JOIN merchants m ON t.merchant_id = m.merchant_id
    WHERE t.amount < 0
    GROUP BY m.category, m.name
)
SELECT *
FROM merchant_totals
WHERE rank_in_category <= 2
ORDER BY category, rank_in_category;


-- @block Window 3: spending spikes (months over 1.5x the customer's average)
-- Step 1 (monthly): spending per customer per month.
-- Step 2 (with_avg): put each customer's average month beside every month.
-- Step 3: keep the months well above average.
WITH monthly AS (
    SELECT a.customer_id,
           DATE_TRUNC('month', t.occurred_at) AS month,   -- round each date down to the 1st of its month
           -SUM(t.amount) AS spend
    FROM transactions t
    JOIN accounts a ON t.account_id = a.account_id
    WHERE t.amount < 0
    GROUP BY a.customer_id, month
),
with_avg AS (
    SELECT customer_id,
           month,
           spend,
           AVG(spend) OVER (PARTITION BY customer_id) AS avg_month   -- same average on all of a customer's rows
    FROM monthly
)
SELECT customer_id,
       month,
       spend,
       ROUND(avg_month, 2) AS avg_month,
       ROUND(spend / avg_month, 2) AS times_average
FROM with_avg
WHERE spend > 1.5 * avg_month
ORDER BY times_average DESC;


-- @block Window 4: each customer's single biggest purchase
-- No GROUP BY: we want to pick one row per customer, not add rows up.
-- Purchases are negative, so sorting ascending puts the biggest purchase first.
WITH ranked AS (
    SELECT a.customer_id,
           m.name AS merchant,
           t.amount,
           t.occurred_at,
           ROW_NUMBER() OVER (
               PARTITION BY a.customer_id          -- numbering restarts for each customer
               ORDER BY t.amount                   -- most negative (biggest purchase) = 1
           ) AS rn
    FROM transactions t
    JOIN accounts a  ON t.account_id = a.account_id
    JOIN merchants m ON t.merchant_id = m.merchant_id
    WHERE t.amount < 0
)
SELECT customer_id,
       merchant,
       -amount AS biggest,
       occurred_at
FROM ranked
WHERE rn = 1
ORDER BY customer_id;


-- @block Window 4 bonus: each customer's top 3 purchases
-- Identical to Window 4, except rn <= 3 instead of rn = 1.
WITH ranked AS (
    SELECT a.customer_id,
           m.name AS merchant,
           t.amount,
           t.occurred_at,
           ROW_NUMBER() OVER (
               PARTITION BY a.customer_id
               ORDER BY t.amount
           ) AS rn
    FROM transactions t
    JOIN accounts a  ON t.account_id = a.account_id
    JOIN merchants m ON t.merchant_id = m.merchant_id
    WHERE t.amount < 0
)
SELECT customer_id,
       rn AS purchase_rank,
       merchant,
       -amount AS amount,
       occurred_at
FROM ranked
WHERE rn <= 3
ORDER BY customer_id, rn;


-- @block Index step 1: before
EXPLAIN ANALYZE
SELECT * FROM transactions WHERE account_id = 42;

-- @block Index step 2: create the index
CREATE INDEX idx_transactions_account_id ON transactions (account_id);

-- @block Index step 4: when an index doesn't help
EXPLAIN ANALYZE
SELECT * FROM transactions WHERE amount < 0;

--@block
CREATE INDEX idx_dates ON transactions (occurred_at);

-- @block
EXPLAIN ANALYZE
SELECT * FROM transactions
WHERE occurred_at >= '2026-10-15' AND occurred_at < '2026-10-16';
