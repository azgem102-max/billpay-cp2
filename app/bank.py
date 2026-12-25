"""Everything that moves money or plans it. Each movement is one database transaction."""
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any, NamedTuple

import rules
from db import transaction
from rules import ApiError, to_sar

Row = sqlite3.Row
Item = dict[str, Any]

RECURRING = """SELECT r.*, s.nickname, s.bill_account_no, b.biller_id, b.name AS biller_name
               FROM recurring_payments r
               JOIN saved_billers s USING (saved_biller_id) JOIN billers b USING (biller_id)"""


class TransferOrder(NamedTuple):
    from_account: int
    to_iban: str
    halalas: int
    note: str | None


# ---------------- look-ups ----------------
def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def business_date(con: sqlite3.Connection) -> date:
    return date.fromisoformat(con.execute("SELECT business_date FROM system_clock").fetchone()[0])


def own_account(con: sqlite3.Connection, customer_id: int, account_id: int) -> Row:
    account = con.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    if account is None:
        raise ApiError(404, "NOT_FOUND", f"Account {account_id} does not exist.")
    if account["customer_id"] != customer_id:
        raise ApiError(403, "NOT_YOUR_ACCOUNT", "This account belongs to another customer.")
    return account


def own_saved_biller(con: sqlite3.Connection, customer_id: int, saved_biller_id: int) -> Row:
    biller = con.execute(
        "SELECT s.*, b.name AS biller_name FROM saved_billers s JOIN billers b USING (biller_id) "
        "WHERE saved_biller_id = ? AND customer_id = ? AND removed = 0", (saved_biller_id, customer_id)).fetchone()
    if biller is None:
        raise ApiError(404, "BILLER_NOT_FOUND", "You have no saved biller with this number.", "saved_biller_id")
    return biller


# ---------------- checks before money leaves ----------------
def check_active(account: Row, field: str | None = None) -> None:
    if account["status"] != "active":
        raise ApiError(422, "ACCOUNT_NOT_ACTIVE", f"Account {account['account_id']} is not active.", field)


def check_limits(con: sqlite3.Connection, account: Row, halalas: int) -> None:
    if halalas > rules.TRANSFER_LIMIT:
        raise ApiError(422, "TRANSFER_LIMIT",
                       f"One payment can be at most {to_sar(rules.TRANSFER_LIMIT):,.2f} SAR.", "amount")
    sent_today = -con.execute(
        "SELECT COALESCE(SUM(amount_halalas), 0) FROM transactions "
        "WHERE account_id = ? AND business_date = ? AND amount_halalas < 0",
        (account["account_id"], business_date(con).isoformat())).fetchone()[0]
    if sent_today + halalas > rules.DAILY_LIMIT:
        raise ApiError(422, "DAILY_LIMIT",
                       f"You can send {to_sar(rules.DAILY_LIMIT - sent_today):,.2f} SAR more today.", "amount")


def check_funds(account: Row, halalas: int) -> None:
    if account["balance_halalas"] < halalas:
        raise ApiError(422, "INSUFFICIENT_FUNDS", "The balance is too low for this amount.", "amount")


# ---------------- movements ----------------
def post(con: sqlite3.Connection, account: Row, kind: str, halalas: int, description: str, reference: str) -> int:
    """Change one balance and write its statement line. Only ever called inside a transaction."""
    balance_after = account["balance_halalas"] + halalas
    con.execute("UPDATE accounts SET balance_halalas = ? WHERE account_id = ?", (balance_after, account["account_id"]))
    con.execute(
        "INSERT INTO transactions (account_id, type, amount_halalas, balance_after_halalas, description, reference, "
        "business_date, posted_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (account["account_id"], kind, halalas, balance_after, description, reference,
         business_date(con).isoformat(), utc_now()))
    return balance_after


def transfer(con: sqlite3.Connection, customer_id: int, order: TransferOrder, key: str | None) -> tuple[int, Item]:
    """Returns 201 and the receipt, or 200 and the first receipt when this key was already used for this order."""
    request = json.dumps(order)
    with transaction(con):
        used = con.execute("SELECT request, answer FROM idempotency_keys WHERE customer_id = ? AND key = ?",
                           (customer_id, key)).fetchone()
        if used and used["request"] == request:
            return 200, json.loads(used["answer"])
        if used:
            raise ApiError(409, "KEY_REUSED", "This Idempotency-Key was already used for a different transfer.")

        sender = own_account(con, customer_id, order.from_account)
        receiver = con.execute("SELECT a.*, c.full_name FROM accounts a JOIN customers c USING (customer_id) "
                               "WHERE iban = ?", (order.to_iban,)).fetchone()
        if receiver is None:
            raise ApiError(404, "BENEFICIARY_NOT_FOUND", "No account has this IBAN.", "to_iban")
        if receiver["account_id"] == sender["account_id"]:
            raise ApiError(400, "SAME_ACCOUNT", "You cannot send money to the same account.", "to_iban")
        check_active(sender)
        check_active(receiver, "to_iban")
        check_limits(con, sender, order.halalas)
        check_funds(sender, order.halalas)

        created_at = utc_now()
        transfer_id = con.execute(
            "INSERT INTO transfers (from_account, to_account, amount_halalas, note, created_at) VALUES (?, ?, ?, ?, ?)",
            (sender["account_id"], receiver["account_id"], order.halalas, order.note, created_at)).lastrowid
        reference = f"TR{transfer_id:010d}"
        sender_name = con.execute("SELECT full_name FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()[0]
        balance_after = post(con, sender, "transfer_out", -order.halalas,
                             f"Transfer to {rules.mask_name(receiver['full_name'])}", reference)
        post(con, receiver, "transfer_in", order.halalas, f"Transfer from {rules.mask_name(sender_name)}", reference)

        answer = find_transfer(con, customer_id, transfer_id) | {"balance_after": to_sar(balance_after)}
        if key:
            con.execute("INSERT INTO idempotency_keys (customer_id, key, request, answer) VALUES (?, ?, ?, ?)",
                        (customer_id, key, request, json.dumps(answer)))
    return 201, answer


def find_transfer(con: sqlite3.Connection, customer_id: int, transfer_id: int) -> Item:
    row = con.execute(
        "SELECT t.*, receiver.iban, c.full_name FROM transfers t "
        "JOIN accounts sender ON sender.account_id = t.from_account "
        "JOIN accounts receiver ON receiver.account_id = t.to_account "
        "JOIN customers c ON c.customer_id = receiver.customer_id "
        "WHERE t.transfer_id = ? AND sender.customer_id = ?", (transfer_id, customer_id)).fetchone()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "You have no transfer with this reference.")
    return {"reference": f"TR{transfer_id:010d}", "status": "completed", "from_account": row["from_account"],
            "to_iban": row["iban"], "to_name": rules.mask_name(row["full_name"]),
            "amount": to_sar(row["amount_halalas"]), "currency": "SAR", "note": row["note"],
            "created_at": row["created_at"]}


def pay_bill(con: sqlite3.Connection, customer_id: int, account_id: int, saved_biller_id: int, halalas: int) -> Item:
    with transaction(con):
        account = own_account(con, customer_id, account_id)
        biller = own_saved_biller(con, customer_id, saved_biller_id)
        check_active(account)
        check_limits(con, account, halalas)
        check_funds(account, halalas)
        created_at = utc_now()
        reference, balance_after = _post_bill(con, account, biller, halalas, created_at)
    return {"reference": reference, "status": "paid", "from_account": account_id, "saved_biller_id": saved_biller_id,
            "biller_name": biller["biller_name"], "amount": to_sar(halalas), "currency": "SAR",
            "balance_after": to_sar(balance_after), "created_at": created_at}


def _post_bill(con: sqlite3.Connection, account: Row, biller: Row, halalas: int, created_at: str,
               schedule_id: int | None = None) -> tuple[str, int]:
    payment_id = con.execute(
        "INSERT INTO bill_payments (account_id, biller_id, bill_account_no, schedule_id, amount_halalas, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (account["account_id"], biller["biller_id"], biller["bill_account_no"], schedule_id, halalas,
         created_at)).lastrowid
    reference = f"BP{payment_id:010d}"
    description = f"{biller['biller_name']} {biller['bill_account_no']}"
    return reference, post(con, account, "bill", -halalas, description, reference)


# ---------------- recurring payments ----------------
def recurring_item(row: Row) -> Item:
    return {"schedule_id": row["schedule_id"], "from_account": row["account_id"],
            "saved_biller_id": row["saved_biller_id"], "biller_name": row["biller_name"], "nickname": row["nickname"],
            "amount": to_sar(row["amount_halalas"]), "pay_day": row["pay_day"], "next_run_date": row["next_run_date"],
            "status": row["status"]}


def list_recurring(con: sqlite3.Connection, customer_id: int) -> list[Item]:
    rows = con.execute(f"{RECURRING} WHERE r.customer_id = ? ORDER BY schedule_id", (customer_id,))
    return [recurring_item(row) for row in rows]


def _own_schedule(con: sqlite3.Connection, customer_id: int, schedule_id: int) -> Row:
    row = con.execute(f"{RECURRING} WHERE schedule_id = ? AND r.customer_id = ?", (schedule_id, customer_id)).fetchone()
    if row is None:
        raise ApiError(404, "NOT_FOUND", f"You have no recurring payment {schedule_id}.")
    return row


def _own_active_schedule(con: sqlite3.Connection, customer_id: int, schedule_id: int) -> Row:
    row = _own_schedule(con, customer_id, schedule_id)
    if row["status"] == "cancelled":
        raise ApiError(409, "CANCELLED", "This recurring payment is already cancelled.")
    return row


def create_recurring(con: sqlite3.Connection, customer_id: int, account_id: int, saved_biller_id: int,
                     halalas: int, pay_day: int) -> Item:
    with transaction(con):
        account = own_account(con, customer_id, account_id)
        own_saved_biller(con, customer_id, saved_biller_id)
        check_active(account)
        first_run = rules.first_due_on_or_after(business_date(con), pay_day)
        schedule_id = con.execute(
            "INSERT INTO recurring_payments (customer_id, account_id, saved_biller_id, amount_halalas, pay_day, "
            "next_run_date) VALUES (?, ?, ?, ?, ?, ?)",
            (customer_id, account_id, saved_biller_id, halalas, pay_day, first_run.isoformat())).lastrowid
        return recurring_item(_own_schedule(con, customer_id, schedule_id))


def change_recurring(con: sqlite3.Connection, customer_id: int, schedule_id: int,
                     halalas: int | None, pay_day: int | None) -> Item:
    with transaction(con):
        row = _own_active_schedule(con, customer_id, schedule_id)
        if halalas is not None:
            con.execute("UPDATE recurring_payments SET amount_halalas = ? WHERE schedule_id = ?",
                        (halalas, schedule_id))
        if pay_day is not None:
            start = business_date(con)
            if row["last_run_date"] == start.isoformat():
                start += timedelta(days=1)   # it already ran today, a new day must not make it run twice
            next_run = rules.first_due_on_or_after(start, pay_day)
            con.execute("UPDATE recurring_payments SET pay_day = ?, next_run_date = ? WHERE schedule_id = ?",
                        (pay_day, next_run.isoformat(), schedule_id))
        return recurring_item(_own_schedule(con, customer_id, schedule_id))


def cancel_recurring(con: sqlite3.Connection, customer_id: int, schedule_id: int) -> None:
    with transaction(con):
        _own_active_schedule(con, customer_id, schedule_id)
        con.execute("UPDATE recurring_payments SET status = 'cancelled' WHERE schedule_id = ?", (schedule_id,))


def run_to(con: sqlite3.Connection, target: date) -> list[Item]:
    """Move the business date forward and run every payment on the way, in date order."""
    if target < business_date(con):
        raise rules.invalid("date", f"date must be on or after the business date {business_date(con)}.")
    done: list[Item] = []
    while result := _run_next(con, target):
        done.append(result)
    return done


def _run_next(con: sqlite3.Connection, target: date) -> Item | None:
    """Run the earliest payment or second try due up to the target. None when nothing is left."""
    with transaction(con):
        row = con.execute(
            f"SELECT *, min(next_run_date, coalesce(retry_date, next_run_date)) AS due_on FROM ({RECURRING}) "
            "WHERE status = 'active' AND due_on <= ? ORDER BY due_on, schedule_id LIMIT 1",
            (target.isoformat(),)).fetchone()
        today = date.fromisoformat(row["due_on"]) if row else target
        con.execute("UPDATE system_clock SET business_date = ?", (today.isoformat(),))
        if row is None:
            return None

        account = own_account(con, row["customer_id"], row["account_id"])
        paid = account["status"] == "active" and account["balance_halalas"] >= row["amount_halalas"]
        if paid:
            _post_bill(con, account, row, row["amount_halalas"], utc_now(), row["schedule_id"])

        if row["retry_date"] == row["due_on"]:   # this was the second try, there is no third
            retry, next_run = None, row["next_run_date"]
        else:
            retry = None if paid else rules.next_business_day(today).isoformat()
            next_run = rules.first_due_on_or_after(today + timedelta(days=1), row["pay_day"]).isoformat()
        con.execute("UPDATE recurring_payments SET retry_date = ?, next_run_date = ?, last_run_date = ? "
                    "WHERE schedule_id = ?", (retry, next_run, today.isoformat(), row["schedule_id"]))
        return {"schedule_id": row["schedule_id"], "date": today.isoformat(), "status": "paid" if paid else "failed"}


# ---------------- proof that no money is lost ----------------
def ledger(con: sqlite3.Connection) -> Item:
    # one statement, so all the numbers are from the same moment even while payments run
    row = con.execute(
        "SELECT (SELECT COUNT(*) FROM accounts), (SELECT SUM(balance_halalas) FROM accounts), "
        "(SELECT COUNT(*) FROM transfers), (SELECT COUNT(*) FROM bill_payments), "
        "(SELECT SUM(opening_halalas) FROM accounts), "
        "(SELECT COALESCE(SUM(amount_halalas), 0) FROM bill_payments)").fetchone()
    return {"accounts": row[0], "total_balance": to_sar(row[1]), "transfers": row[2], "bill_payments": row[3],
            "opening_total": to_sar(row[4]), "paid_to_billers": to_sar(row[5])}
