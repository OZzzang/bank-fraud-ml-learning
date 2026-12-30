"""
Fill the `bank` database with realistic fake data.

What it does:
  1. Empties all four tables (your hand-typed test rows are removed)
  2. Adds merchants, customers, accounts and ~6 months of transactions
  3. Prints how many rows each table ended up with

Run it from your project folder in Ubuntu:
    python3 generate_data.py

It connects to the `bank` database as your Linux user, the same way
`psql bank` does, so no password is needed.
"""

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import psycopg
from faker import Faker

# ---------------------------------------------------------------------------
# Settings: change these to make more or less data
# ---------------------------------------------------------------------------
NUM_CUSTOMERS = 500
START_DATE = date(2026, 7, 1)
END_DATE = date(2026, 12, 31)
SEED = 42  # same seed = same data every run, so your query results are repeatable

fake = Faker("en_CA")
Faker.seed(SEED)
random.seed(SEED)

# (merchant name, category, min amount, max amount)
MERCHANTS = [
    ("Tim Hortons", "Food", 2, 15),
    ("Starbucks", "Food", 4, 12),
    ("McDonald's", "Food", 6, 20),
    ("Subway", "Food", 8, 18),
    ("Loblaws", "Groceries", 25, 220),
    ("No Frills", "Groceries", 20, 160),
    ("Costco", "Groceries", 60, 350),
    ("Metro", "Groceries", 20, 180),
    ("Netflix", "Entertainment", 17, 21),
    ("Spotify", "Entertainment", 11, 13),
    ("Cineplex", "Entertainment", 14, 45),
    ("Steam", "Entertainment", 5, 80),
    ("Petro-Canada", "Transportation", 35, 95),
    ("Esso", "Transportation", 35, 95),
    ("Uber", "Transportation", 9, 45),
    ("Presto", "Transportation", 20, 60),
    ("Amazon", "Shopping", 10, 250),
    ("Canadian Tire", "Shopping", 15, 300),
    ("Best Buy", "Shopping", 25, 900),
    ("Winners", "Shopping", 15, 120),
    ("Rogers", "Bills", 60, 130),
    ("Hydro One", "Bills", 70, 220),
    ("Shoppers Drug Mart", "Health", 8, 90),
]

# How likely each category is to be picked for a purchase (higher = more often)
CATEGORY_WEIGHTS = {
    "Food": 30, "Groceries": 20, "Transportation": 15, "Shopping": 15,
    "Entertainment": 8, "Health": 7, "Bills": 5,
}


def money(low, high):
    """A random dollar amount between low and high, as an exact Decimal."""
    return Decimal(random.uniform(low, high)).quantize(Decimal("0.01"))


def random_moment(day):
    """A random time during the given day (between 7am and 11pm)."""
    seconds = random.randint(7 * 3600, 23 * 3600)
    return datetime.combine(day, time()) + timedelta(seconds=seconds)


def every_n_days(first, n):
    """Dates from `first` up to END_DATE, n days apart."""
    d = first
    while d <= END_DATE:
        yield d
        d += timedelta(days=n)


def month_starts():
    """The 1st of every month in the date range."""
    d = START_DATE.replace(day=1)
    while d <= END_DATE:
        if d >= START_DATE:
            yield d
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def main():
    with psycopg.connect(dbname="bank") as conn:
        with conn.cursor() as cur:
            # 1. Start clean. RESTART IDENTITY resets the SERIAL counters to 1.
            cur.execute(
                "TRUNCATE transactions, accounts, merchants, customers "
                "RESTART IDENTITY CASCADE"
            )

            # 2. Merchants. RETURNING hands back the ID the database assigned,
            #    so we never have to guess what the IDs are.
            merchants_by_category = {}
            for name, category, low, high in MERCHANTS:
                cur.execute(
                    "INSERT INTO merchants (name, category) VALUES (%s, %s) "
                    "RETURNING merchant_id",
                    (name, category),
                )
                merchant_id = cur.fetchone()[0]
                merchants_by_category.setdefault(category, []).append(
                    (merchant_id, low, high)
                )

            categories = list(CATEGORY_WEIGHTS)
            weights = list(CATEGORY_WEIGHTS.values())

            def random_purchase():
                category = random.choices(categories, weights)[0]
                merchant_id, low, high = random.choice(merchants_by_category[category])
                return merchant_id, -money(low, high)  # negative = money out

            # Collect transaction rows here, then load them all at once below
            transactions = []

            for _ in range(NUM_CUSTOMERS):
                # 3. One customer
                cur.execute(
                    "INSERT INTO customers (first_name, last_name, email, created_at) "
                    "VALUES (%s, %s, %s, %s) RETURNING customer_id",
                    (
                        fake.first_name(),
                        fake.last_name(),
                        fake.unique.email(),
                        fake.date_time_between(start_date="-5y", end_date=START_DATE),
                    ),
                )
                customer_id = cur.fetchone()[0]

                # 4. Their accounts: everyone has chequing, some also have
                #    savings and/or a credit card
                account_types = ["chequing"]
                if random.random() < 0.6:
                    account_types.append("savings")
                if random.random() < 0.5:
                    account_types.append("credit")

                for account_type in account_types:
                    cur.execute(
                        "INSERT INTO accounts (customer_id, account_type, opened_at) "
                        "VALUES (%s, %s, %s) RETURNING account_id",
                        (
                            customer_id,
                            account_type,
                            fake.date_between(start_date="-5y", end_date=START_DATE),
                        ),
                    )
                    account_id = cur.fetchone()[0]

                    # 5. Transactions for this account
                    if account_type == "chequing":
                        # A paycheque every 14 days (positive, no merchant)
                        pay = money(1800, 4000)
                        first_payday = START_DATE + timedelta(days=random.randint(0, 13))
                        for payday in every_n_days(first_payday, 14):
                            transactions.append(
                                (account_id, None, pay, datetime.combine(payday, time(9)))
                            )
                        # Everyday purchases
                        days = (END_DATE - START_DATE).days + 1
                        for _ in range(random.randint(15, 45) * days // 30):
                            day = START_DATE + timedelta(days=random.randrange(days))
                            merchant_id, amount = random_purchase()
                            transactions.append(
                                (account_id, merchant_id, amount, random_moment(day))
                            )

                    elif account_type == "savings":
                        # A monthly transfer in, and the odd withdrawal
                        # (never more than what's in the account)
                        balance = money(0, 5000)  # money saved before START_DATE
                        transactions.append(
                            (account_id, None, balance, datetime.combine(START_DATE, time(8)))
                        )
                        for month in month_starts():
                            deposit = money(50, 600)
                            balance += deposit
                            transactions.append(
                                (account_id, None, deposit, datetime.combine(month, time(10)))
                            )
                            if random.random() < 0.15:
                                withdrawal = min(money(100, 1000), balance)
                                balance -= withdrawal
                                day = month + timedelta(days=random.randint(5, 25))
                                transactions.append(
                                    (account_id, None, -withdrawal, random_moment(day))
                                )

                    else:  # credit
                        # Negative = a charge on the card, positive = a payment
                        days = (END_DATE - START_DATE).days + 1
                        for _ in range(random.randint(5, 20) * days // 30):
                            day = START_DATE + timedelta(days=random.randrange(days))
                            merchant_id, amount = random_purchase()
                            transactions.append(
                                (account_id, merchant_id, amount, random_moment(day))
                            )
                        for month in month_starts():
                            transactions.append(
                                (account_id, None, money(100, 800),
                                 datetime.combine(month + timedelta(days=20), time(12)))
                            )

            # 6. A few unusually large purchases, as practice for spotting
            #    outliers (and later, for fraud detection)
            cur.execute("SELECT account_id FROM accounts WHERE account_type <> 'savings'")
            spendable = [row[0] for row in cur.fetchall()]
            days = (END_DATE - START_DATE).days + 1
            for account_id in random.sample(spendable, k=max(1, len(spendable) // 50)):
                merchant_id, _ = random_purchase()
                day = START_DATE + timedelta(days=random.randrange(days))
                transactions.append(
                    (account_id, merchant_id, -money(1500, 5000), random_moment(day))
                )

            # 7. Load every transaction in one go. COPY is PostgreSQL's fast
            #    bulk-loading command: much quicker than one INSERT per row.
            transactions.sort(key=lambda row: row[3])  # oldest first
            with cur.copy(
                "COPY transactions (account_id, merchant_id, amount, occurred_at) "
                "FROM STDIN"
            ) as copy:
                for row in transactions:
                    copy.write_row(row)

            # 8. Summary
            print("Done! Rows per table:")
            for table in ["customers", "accounts", "merchants", "transactions"]:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"  {table:<13} {cur.fetchone()[0]:>7,}")

    # Leaving the `with psycopg.connect(...)` block commits everything.
    # If anything above crashed, nothing would be saved (all or nothing).


if __name__ == "__main__":
    main()
