"""The API: one small function for each route in docs/contract.md, and the table that lists them."""
import hmac
import re
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

import auth
import bank
import db
import rules
from rules import ApiError, to_sar

VERSION = "2.0.0"
OPEN, CUSTOMER, TEST = "open", "customer", "test"   # who may call a route


@dataclass
class Request:
    open_db: Callable[[], sqlite3.Connection]
    headers: Mapping[str, str]
    path_value: str = ""                             # the {id} or {reference} in the path
    query: dict[str, str] = field(default_factory=dict)
    body: dict[str, Any] = field(default_factory=dict)
    token: str = ""
    customer_id: int = 0

    @property
    def con(self) -> sqlite3.Connection:
        return self.open_db()   # only when needed, so /api/health can still answer when the database cannot be opened


Answer = tuple[int, Any]


# ---------------- session ----------------
def health(req: Request) -> Answer:
    try:
        today, state = bank.business_date(req.con).isoformat(), "UP"
    except sqlite3.Error:
        today, state = None, "DOWN"
    return (200 if state == "UP" else 503), {"status": state, "version": VERSION, "business_date": today,
                                             "checks": {"database": state}}


def login(req: Request) -> Answer:
    username = rules.read_text(req.body, "username", 100)
    password = req.body.get("password")
    if not isinstance(password, str) or not password:
        raise rules.invalid("password", "password is required and must be text.")
    password_hash = auth.hash_password(password)     # slow on purpose, so outside the transaction

    with db.transaction(req.con):
        customer = req.con.execute("SELECT * FROM customers WHERE username = ?", (username,)).fetchone()
        if customer and customer["failed_logins"] >= auth.WRONG_PASSWORDS_ALLOWED:
            raise ApiError(423, "LOCKED", "This user is locked after 3 wrong passwords.")
        correct = customer is not None and hmac.compare_digest(password_hash, customer["password_hash"])
        if customer and (customer["failed_logins"] or not correct):
            req.con.execute("UPDATE customers SET failed_logins = ? WHERE customer_id = ?",
                            (0 if correct else customer["failed_logins"] + 1, customer["customer_id"]))
    if not correct:                                  # after the transaction, or the count would be rolled back
        raise ApiError(401, "INVALID_CREDENTIALS", "The username or the password is wrong.")
    return 200, {"token": auth.tokens.create(customer["customer_id"]), "customer_id": customer["customer_id"],
                 "full_name": customer["full_name"], "expires_in": auth.TOKEN_SECONDS}


def logout(req: Request) -> Answer:
    auth.tokens.remove(req.token)
    return 204, None


# ---------------- accounts ----------------
def accounts(req: Request) -> Answer:
    rows = req.con.execute("SELECT * FROM accounts WHERE customer_id = ? ORDER BY account_id", (req.customer_id,))
    return 200, [{"account_id": a["account_id"], "name": a["name"], "iban": a["iban"], "currency": "SAR",
                  "balance": to_sar(a["balance_halalas"]), "status": a["status"]} for a in rows]


def balance(req: Request) -> Answer:
    account = bank.own_account(req.con, req.customer_id, int(req.path_value))
    return 200, {"account_id": account["account_id"], "currency": "SAR", "balance": to_sar(account["balance_halalas"]),
                 "as_of": bank.utc_now()}


def transactions(req: Request) -> Answer:
    limit = rules.read_limit(req.query.get("limit", "20"))
    account = bank.own_account(req.con, req.customer_id, int(req.path_value))
    rows = req.con.execute("SELECT * FROM transactions WHERE account_id = ? ORDER BY transaction_id DESC LIMIT ?",
                           (account["account_id"], limit))
    return 200, [{"transaction_id": t["transaction_id"], "type": t["type"], "amount": to_sar(t["amount_halalas"]),
                  "balance_after": to_sar(t["balance_after_halalas"]), "description": t["description"],
                  "reference": t["reference"], "posted_at": t["posted_at"]} for t in rows]


# ---------------- transfers ----------------
def create_transfer(req: Request) -> Answer:
    order = bank.TransferOrder(
        from_account=rules.read_id(req.body, "from_account"),
        to_iban=rules.read_iban(req.body),
        halalas=rules.read_amount(req.body),
        note=rules.read_text(req.body, "note", 140) if req.body.get("note") not in (None, "") else None)
    key = req.headers.get("Idempotency-Key")
    if key is not None and not 1 <= len(key.strip()) <= 100:
        raise rules.invalid("Idempotency-Key", "Idempotency-Key must have 1 to 100 characters.")
    return bank.transfer(req.con, req.customer_id, order, key)


def get_transfer(req: Request) -> Answer:
    return 200, bank.find_transfer(req.con, req.customer_id, int(req.path_value))


# ---------------- billers ----------------
def billers(req: Request) -> Answer:
    return 200, [dict(b) for b in req.con.execute("SELECT biller_id, name, category FROM billers ORDER BY biller_id")]


def _saved_biller_item(row: sqlite3.Row) -> dict[str, Any]:
    return {k: row[k] for k in ("saved_biller_id", "biller_id", "biller_name", "bill_account_no", "nickname")}


def saved_billers(req: Request) -> Answer:
    rows = req.con.execute(
        "SELECT s.*, b.name AS biller_name FROM saved_billers s JOIN billers b USING (biller_id) "
        "WHERE customer_id = ? AND removed = 0 ORDER BY saved_biller_id", (req.customer_id,))
    return 200, [_saved_biller_item(row) for row in rows]


def save_biller(req: Request) -> Answer:
    biller_id = rules.read_id(req.body, "biller_id")
    number = rules.read_bill_account_no(req.body)
    nickname = rules.read_text(req.body, "nickname", 40)
    with db.transaction(req.con):
        if not req.con.execute("SELECT 1 FROM billers WHERE biller_id = ?", (biller_id,)).fetchone():
            raise ApiError(404, "BILLER_NOT_FOUND", f"Biller {biller_id} does not exist.", "biller_id")
        if req.con.execute("SELECT 1 FROM saved_billers WHERE customer_id = ? AND biller_id = ? "
                           "AND bill_account_no = ? AND removed = 0", (req.customer_id, biller_id, number)).fetchone():
            raise ApiError(409, "ALREADY_SAVED", "You already saved this bill.", "bill_account_no")
        new_id = req.con.execute(
            "INSERT INTO saved_billers (customer_id, biller_id, bill_account_no, nickname) VALUES (?, ?, ?, ?)",
            (req.customer_id, biller_id, number, nickname)).lastrowid
        return 201, _saved_biller_item(bank.own_saved_biller(req.con, req.customer_id, new_id))


def delete_saved_biller(req: Request) -> Answer:
    saved_biller_id = int(req.path_value)
    with db.transaction(req.con):
        found = req.con.execute("UPDATE saved_billers SET removed = 1 "
                                "WHERE saved_biller_id = ? AND customer_id = ? AND removed = 0",
                                (saved_biller_id, req.customer_id)).rowcount
        if not found:
            raise ApiError(404, "NOT_FOUND", f"You have no saved biller {saved_biller_id}.")
        if req.con.execute("SELECT 1 FROM recurring_payments WHERE saved_biller_id = ? AND status = 'active'",
                           (saved_biller_id,)).fetchone():
            raise ApiError(409, "IN_USE", "Cancel the recurring payment of this biller first.")
    return 204, None


def pay_bill(req: Request) -> Answer:
    return 201, bank.pay_bill(req.con, req.customer_id, rules.read_id(req.body, "from_account"),
                              rules.read_id(req.body, "saved_biller_id"), rules.read_amount(req.body))


# ---------------- recurring payments ----------------
def recurring(req: Request) -> Answer:
    return 200, bank.list_recurring(req.con, req.customer_id)


def create_recurring(req: Request) -> Answer:
    return 201, bank.create_recurring(
        req.con, req.customer_id, rules.read_id(req.body, "from_account"), rules.read_id(req.body, "saved_biller_id"),
        rules.read_recurring_amount(req.body), rules.read_pay_day(req.body))


def change_recurring(req: Request) -> Answer:
    if not req.body.keys() & {"amount", "pay_day"}:
        raise rules.invalid("amount", "Send amount, pay_day or both.")
    return 200, bank.change_recurring(
        req.con, req.customer_id, int(req.path_value),
        rules.read_recurring_amount(req.body) if "amount" in req.body else None,
        rules.read_pay_day(req.body) if "pay_day" in req.body else None)


def cancel_recurring(req: Request) -> Answer:
    bank.cancel_recurring(req.con, req.customer_id, int(req.path_value))
    return 204, None


# ---------------- test helpers, only there when BILLPAY_TEST_KEY is set ----------------
def test_reset(req: Request) -> Answer:
    db.rebuild(req.con)
    auth.tokens.clear()
    return 200, {"status": "reset", "business_date": bank.business_date(req.con).isoformat()}


def test_run_to(req: Request) -> Answer:
    target = rules.read_date(req.body, "date")
    payments = bank.run_to(req.con, target)
    return 200, {"business_date": target.isoformat(), "payments": payments}


def test_ledger(req: Request) -> Answer:
    return 200, bank.ledger(req.con)


class Route:
    def __init__(self, method: str, path: str, function: Callable[[Request], Answer],
                 access: str = CUSTOMER, reads_body: bool = False):
        self.method, self.function, self.access, self.reads_body = method, function, access, reads_body
        self.path = re.compile(path)


ID = r"([0-9]{1,18})"   # 18 digits always fit in a SQLite integer
ROUTES = [
    Route("GET", "/api/health", health, OPEN),
    Route("POST", "/api/login", login, OPEN, reads_body=True),
    Route("POST", "/api/logout", logout),
    Route("GET", "/api/accounts", accounts),
    Route("GET", f"/api/accounts/{ID}/balance", balance),
    Route("GET", f"/api/accounts/{ID}/transactions", transactions),
    Route("POST", "/api/transfers", create_transfer, reads_body=True),
    Route("GET", "/api/transfers/TR([0-9]{10})", get_transfer),
    Route("GET", "/api/billers", billers),
    Route("GET", "/api/saved-billers", saved_billers),
    Route("POST", "/api/saved-billers", save_biller, reads_body=True),
    Route("DELETE", f"/api/saved-billers/{ID}", delete_saved_biller),
    Route("POST", "/api/bill-payments", pay_bill, reads_body=True),
    Route("GET", "/api/recurring-payments", recurring),
    Route("POST", "/api/recurring-payments", create_recurring, reads_body=True),
    Route("PATCH", f"/api/recurring-payments/{ID}", change_recurring, reads_body=True),
    Route("DELETE", f"/api/recurring-payments/{ID}", cancel_recurring),
    Route("POST", "/api/test/reset", test_reset, TEST),
    Route("POST", "/api/test/run-to", test_run_to, TEST, reads_body=True),
    Route("GET", "/api/test/ledger", test_ledger, TEST),
]
