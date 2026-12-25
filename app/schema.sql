-- BillPay 2.0 database. Money is stored as whole halalas (1 SAR = 100 halalas).
-- db.rebuild() runs this file, so every table is dropped first, children before parents.
DROP TABLE IF EXISTS idempotency_keys;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS bill_payments;
DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recurring_payments;
DROP TABLE IF EXISTS saved_billers;
DROP TABLE IF EXISTS billers;
DROP TABLE IF EXISTS accounts;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS system_clock;

CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE,
    full_name     TEXT    NOT NULL,
    mobile        TEXT    NOT NULL,
    password_hash BLOB    NOT NULL,
    failed_logins INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE accounts (
    account_id      INTEGER PRIMARY KEY,
    customer_id     INTEGER NOT NULL REFERENCES customers,
    name            TEXT    NOT NULL,
    iban            TEXT    UNIQUE,              -- empty in seed.sql for main accounts, filled from the CSV
    balance_halalas INTEGER NOT NULL CHECK (balance_halalas >= 0),
    opening_halalas INTEGER NOT NULL DEFAULT 0,  -- balance right after the rebuild, for the ledger check
    status          TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended'))
);
CREATE INDEX accounts_by_customer ON accounts (customer_id);

CREATE TABLE billers (
    biller_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    category  TEXT NOT NULL
);

CREATE TABLE saved_billers (
    saved_biller_id INTEGER PRIMARY KEY,
    customer_id     INTEGER NOT NULL REFERENCES customers,
    biller_id       INTEGER NOT NULL REFERENCES billers,
    bill_account_no TEXT    NOT NULL,
    nickname        TEXT    NOT NULL,
    removed         INTEGER NOT NULL DEFAULT 0   -- deleted rows stay, cancelled recurring payments still show their name
);
CREATE UNIQUE INDEX saved_biller_once ON saved_billers (customer_id, biller_id, bill_account_no) WHERE removed = 0;

CREATE TABLE recurring_payments (
    schedule_id     INTEGER PRIMARY KEY,
    customer_id     INTEGER NOT NULL REFERENCES customers,
    account_id      INTEGER NOT NULL REFERENCES accounts,
    saved_biller_id INTEGER NOT NULL REFERENCES saved_billers,
    amount_halalas  INTEGER NOT NULL CHECK (amount_halalas > 0),
    pay_day         INTEGER NOT NULL CHECK (pay_day BETWEEN 1 AND 31),
    next_run_date   TEXT    NOT NULL,
    retry_date      TEXT,                        -- set only between a failed payment and its second try
    last_run_date   TEXT,
    status          TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled'))
);

CREATE TABLE transfers (
    transfer_id    INTEGER PRIMARY KEY,
    from_account   INTEGER NOT NULL REFERENCES accounts,
    to_account     INTEGER NOT NULL REFERENCES accounts,
    amount_halalas INTEGER NOT NULL CHECK (amount_halalas > 0),
    note           TEXT,
    created_at     TEXT    NOT NULL,
    CHECK (from_account <> to_account)
);

CREATE TABLE bill_payments (
    bill_payment_id INTEGER PRIMARY KEY,
    account_id      INTEGER NOT NULL REFERENCES accounts,
    biller_id       INTEGER NOT NULL REFERENCES billers,
    bill_account_no TEXT    NOT NULL,
    schedule_id     INTEGER REFERENCES recurring_payments,
    amount_halalas  INTEGER NOT NULL CHECK (amount_halalas > 0),
    created_at      TEXT    NOT NULL
);

-- One line on an account statement. A transfer writes two, a bill payment writes one.
CREATE TABLE transactions (
    transaction_id        INTEGER PRIMARY KEY,
    account_id            INTEGER NOT NULL REFERENCES accounts,
    type                  TEXT    NOT NULL CHECK (type IN ('transfer_out', 'transfer_in', 'bill')),
    amount_halalas        INTEGER NOT NULL,      -- negative when money leaves
    balance_after_halalas INTEGER NOT NULL,
    description           TEXT    NOT NULL,
    reference             TEXT    NOT NULL,
    business_date         TEXT    NOT NULL,
    posted_at             TEXT    NOT NULL
);
CREATE INDEX transactions_by_account ON transactions (account_id, business_date);

CREATE TABLE idempotency_keys (
    customer_id INTEGER NOT NULL REFERENCES customers,
    key         TEXT    NOT NULL,
    request     TEXT    NOT NULL,
    answer      TEXT    NOT NULL,
    PRIMARY KEY (customer_id, key)
);

CREATE TABLE system_clock (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    business_date TEXT NOT NULL
);
