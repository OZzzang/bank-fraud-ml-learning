INSERT INTO customers (first_name, last_name, email) VALUES
  ('Owen', 'Test', 'owen@example.com'),
  ('Maya', 'Chen', 'maya@example.com');

INSERT INTO accounts (customer_id, account_type) VALUES
  (1, 'chequing'), (1, 'savings'), (2, 'chequing');

INSERT INTO merchants (name, category) VALUES
  ('Tim Hortons', 'Food'), ('Loblaws', 'Groceries'), ('Netflix', 'Entertainment');

INSERT INTO transactions (account_id, merchant_id, amount, occurred_at) VALUES
  (1, NULL,  2000.00, '2026-12-01 09:00'),
  (1, 1,       -4.75, '2026-12-02 08:15'),
  (1, 2,      -86.40, '2026-12-05 17:30'),
  (1, 3,      -16.99, '2026-12-10 00:00'),
  (3, NULL,  1500.00, '2026-12-01 09:00'),
  (3, 1,       -6.20, '2026-12-03 12:10');
