"""
Add labelled fraud to the bank database, for the ML lessons.

What it does:
  1. Adds an `is_fraud` column to transactions (true / false)
  2. Marks the ~15 huge purchases from generate_data.py as fraud
  3. Simulates stolen cards: about 250 accounts get a short burst of
     fraudulent purchases (~750 rows in total)
  4. Moves a few percent of normal purchases to late at night, so
     "happened at night" is a clue, not a giveaway

Fraud here is realistic on purpose: some of it is obvious (a $2,000
Starbucks order at 3am), some looks completely normal. A model can't
catch everything, just like at a real bank.

Run it AFTER generate_data.py:
    python3 add_fraud.py
To start over, run generate_data.py again, then this script.
"""

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import psycopg

SEED = 7
START_DATE = date(2026, 7, 1)
END_DATE = date(2026, 12, 31)
NUM_COMPROMISED_ACCOUNTS = 250

random.seed(SEED)

# Same price ranges as generate_data.py: (name, min, max)
PRICE_RANGES = {
    "Tim Hortons": (2, 15), "Starbucks": (4, 12), "McDonald's": (6, 20),
    "Subway": (8, 18), "Loblaws": (25, 220), "No Frills": (20, 160),
    "Costco": (60, 350), "Metro": (20, 180), "Netflix": (17, 21),
    "Spotify": (11, 13), "Cineplex": (14, 45), "Steam": (5, 80),
    "Petro-Canada": (35, 95), "Esso": (35, 95), "Uber": (9, 45),
    "Presto": (20, 60), "Amazon": (10, 250), "Canadian Tire": (15, 300),
    "Best Buy": (25, 900), "Winners": (15, 120), "Rogers": (60, 130),
    "Hydro One": (70, 220), "Shoppers Drug Mart": (8, 90),
}
# Fraudsters favour things that are easy to resell
FAVOURITE_TARGETS = ["Best Buy", "Amazon", "Canadian Tire", "Winners", "Steam"]


def money(low, high):
    return Decimal(random.uniform(low, high)).quantize(Decimal("0.01"))


def main():
    with psycopg.connect(dbname="bank") as conn:
        with conn.cursor() as cur:
            # 1. The label column. Every existing row starts as "not fraud".
            cur.execute(
                "ALTER TABLE transactions "
                "ADD COLUMN IF NOT EXISTS is_fraud BOOLEAN NOT NULL DEFAULT false"
            )
            # Only run once per fresh dataset, so fraud isn't added twice
            cur.execute("SELECT COUNT(*) FROM transactions WHERE is_fraud")
            if cur.fetchone()[0] > 0:
                print("Fraud was already added. To start over, run "
                      "generate_data.py first, then this script again.")
                return

            # 2. The huge purchases from generate_data.py are fraud
            cur.execute("UPDATE transactions SET is_fraud = true WHERE amount < -1500")

            # 3. Normal purchases at night: move every 40th purchase to
            #    between midnight and 6am (same day). Based on the ID, so
            #    rerunning picks the same rows and gives the same result.
            cur.execute("""
                UPDATE transactions
                SET occurred_at = date_trunc('day', occurred_at)
                                  + make_interval(hours => (transaction_id % 6)::int,
                                                  mins  => (transaction_id % 60)::int)
                WHERE merchant_id IS NOT NULL
                  AND amount < 0
                  AND NOT is_fraud
                  AND transaction_id % 40 = 0
            """)

            # 4. Stolen cards
            cur.execute("SELECT merchant_id, name FROM merchants")
            merchant_ids = {name: mid for mid, name in cur.fetchall()}

            cur.execute(
                "SELECT account_id FROM accounts "
                "WHERE account_type IN ('chequing', 'credit') ORDER BY account_id"
            )
            spendable = [row[0] for row in cur.fetchall()]
            compromised = random.sample(spendable, NUM_COMPROMISED_ACCOUNTS)

            fraud_rows = []
            days = (END_DATE - START_DATE).days + 1
            for account_id in compromised:
                # The card gets used for a burst of 1-6 purchases over a few hours
                start = datetime.combine(
                    START_DATE + timedelta(days=random.randrange(days - 1)), time()
                )
                if random.random() < 0.5:
                    start += timedelta(hours=random.uniform(0, 5))    # at night
                else:
                    start += timedelta(hours=random.uniform(7, 20))   # in the day
                moment = start
                for _ in range(random.choice([1, 1, 2, 3, 4, 5, 6])):
                    if random.random() < 0.6:
                        name = random.choice(FAVOURITE_TARGETS)
                    else:
                        name = random.choice(list(PRICE_RANGES))
                    low, high = PRICE_RANGES[name]
                    if random.random() < 0.6:
                        amount = money(high * 1.2, high * 3)   # unusually big
                    else:
                        amount = money(low, high)              # looks normal
                    fraud_rows.append(
                        (account_id, merchant_ids[name], -amount, moment, True)
                    )
                    moment += timedelta(minutes=random.uniform(2, 90))

            with cur.copy(
                "COPY transactions (account_id, merchant_id, amount, occurred_at, is_fraud) "
                "FROM STDIN"
            ) as copy:
                for row in fraud_rows:
                    copy.write_row(row)

            # 5. Summary
            cur.execute("""
                SELECT COUNT(*) FILTER (WHERE is_fraud),
                       COUNT(*),
                       ROUND(100.0 * COUNT(*) FILTER (WHERE is_fraud) / COUNT(*), 2)
                FROM transactions
                WHERE amount < 0 AND merchant_id IS NOT NULL
            """)
            fraud, total, pct = cur.fetchone()
            print(f"Done! {fraud:,} fraudulent purchases out of {total:,} ({pct}%)")


if __name__ == "__main__":
    main()
