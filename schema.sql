DROP TABLE IF EXISTS transactions, accounts, merchants, customers;

CREATE TABLE customers (
    customer_id  SERIAL PRIMARY KEY,
    first_name   TEXT NOT NULL,
    last_name    TEXT NOT NULL,
    email        TEXT UNIQUE NOT NULL,
    created_at   TIMESTAMP DEFAULT now()
);

CREATE TABLE accounts (
    account_id    SERIAL PRIMARY KEY,
    customer_id   INT NOT NULL REFERENCES customers(customer_id),
    account_type  TEXT NOT NULL CHECK (account_type IN ('chequing', 'savings', 'credit')),
    opened_at     DATE DEFAULT CURRENT_DATE
);

CREATE TABLE merchants (
    merchant_id  SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    category     TEXT NOT NULL
);

CREATE TABLE transactions (
    transaction_id  SERIAL PRIMARY KEY,
    account_id      INT NOT NULL REFERENCES accounts(account_id),
    merchant_id     INT REFERENCES merchants(merchant_id),
    amount          NUMERIC(12, 2) NOT NULL,
    occurred_at     TIMESTAMP NOT NULL DEFAULT now()
);
