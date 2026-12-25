"""SQLite: connections, write transactions and the rebuild from the test data."""
import csv
import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import auth

HERE = Path(__file__).resolve().parent
DB_PATH = os.environ.get("BILLPAY_DB") or str(HERE / "billpay.db")
DATA_DIR = Path(os.environ.get("BILLPAY_DATA") or HERE.parent / "test-data")

# WAL lets people read balances while one payment is being written. With "DELETE" readers and the writer
# wait for each other, which is the first thing to look at when the load test gets slow.
JOURNAL_MODE = "WAL"
# NORMAL flushes to disk at checkpoints only. A power cut can lose the last payments but never half of one.
SYNCHRONOUS = "NORMAL"
BUSY_TIMEOUT_S = 10

# SQLite takes one writer at a time. Queueing here is fair and wakes the next thread at once,
# SQLite's own waiting sleeps and tries again.
_writer = threading.Lock()


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=BUSY_TIMEOUT_S, isolation_level=None)   # we write BEGIN ourselves
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute(f"PRAGMA journal_mode = {JOURNAL_MODE}")
    con.execute(f"PRAGMA synchronous = {SYNCHRONOUS}")
    return con


@contextmanager
def transaction(con: sqlite3.Connection) -> Iterator[None]:
    """Everything inside is saved together, or not at all."""
    with _writer:
        con.execute("BEGIN IMMEDIATE")   # take the write lock before reading, so a balance cannot change under us
        try:
            yield
            con.commit()
        except BaseException:
            con.rollback()
            raise


def rebuild(con: sqlite3.Connection) -> None:
    """Back to the first day. One transaction, so a request at the same moment sees the old bank or the new one."""
    with open(DATA_DIR / "customers.masked.csv", encoding="utf-8-sig", newline="") as file:
        customers = list(csv.DictReader(file))
    password_hash = auth.hash_password(os.environ["BILLPAY_PASSWORD"])   # one password for all test customers

    with transaction(con):
        _run_script(con, HERE / "schema.sql")
        con.executemany(
            "INSERT INTO customers (customer_id, username, full_name, mobile, password_hash) VALUES (?, ?, ?, ?, ?)",
            [(int(c["customer_id"]), c["username"], c["full_name"], c["mobile"], password_hash) for c in customers])
        _run_script(con, DATA_DIR / "seed.sql")
        con.executemany("UPDATE accounts SET iban = ? WHERE account_id = ?",
                        [(c["iban"], int(c["customer_id"]) * 1000 + 1) for c in customers])
        con.execute("UPDATE accounts SET opening_halalas = balance_halalas")


def _run_script(con: sqlite3.Connection, path: Path) -> None:
    """Like executescript(), which we cannot use because it commits the open transaction."""
    statement = ""
    for line in path.read_text(encoding="utf-8-sig").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            con.execute(statement)
            statement = ""
