"""Pure rules: money, field checks and payment dates. No database and no HTTP in this file."""
import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

TRANSFER_LIMIT = 20_000_00       # halalas, one payment
DAILY_LIMIT = 50_000_00          # halalas, one account in one business day
WEEKEND = (4, 5)                 # Friday, Saturday
LARGEST_ID = 2**63 - 1           # what a SQLite integer can hold

Body = dict[str, Any]


class ApiError(Exception):
    """A refusal that the caller sees as {"error": {code, message, field}}."""

    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.field = status, code, message, field


def invalid(field: str, message: str) -> ApiError:
    return ApiError(400, "INVALID_FIELD", message, field)


# ---------------- money and names ----------------
def to_sar(halalas: int) -> float:
    return halalas / 100


def mask_name(full_name: str) -> str:
    """'Customer 4138' becomes 'C******* 4138': enough to recognise a person, not to identify one."""
    return " ".join(w if w.isdigit() else w[0] + "*" * (len(w) - 1) for w in full_name.split())


# ---------------- field checks ----------------
def read_id(body: Body, field: str) -> int:
    value = body.get(field)
    # bool is a kind of int in Python, so true would pass as 1
    if not isinstance(value, int) or isinstance(value, bool) or not 0 < value <= LARGEST_ID:
        raise invalid(field, f"{field} must be a whole number above 0.")
    return value


def read_text(body: Body, field: str, longest: int) -> str:
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise invalid(field, f"{field} is required and must be text.")
    value = value.strip()
    if len(value) > longest:
        raise invalid(field, f"{field} can have at most {longest} characters.")
    if any("\ud800" <= c <= "\udfff" for c in value):   # half of an emoji: cannot be stored as UTF-8
        raise invalid(field, f"{field} has a broken character.")
    return value


def read_amount(body: Body) -> int:
    """The amount in halalas. The JSON reader gives int or Decimal, never float, so nothing is rounded."""
    value = body.get("amount")
    if not isinstance(value, (int, Decimal)) or isinstance(value, bool):
        raise invalid("amount", "amount is required and must be a number.")
    if value <= 0:
        raise invalid("amount", "amount must be more than 0.")
    try:
        rounded = Decimal(value).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise invalid("amount", "amount is too large.") from None
    if rounded != value:
        raise invalid("amount", "amount can have at most 2 decimals.")
    return int(rounded * 100)


def read_recurring_amount(body: Body) -> int:
    halalas = read_amount(body)
    if halalas > TRANSFER_LIMIT:
        raise invalid("amount", f"amount can be at most {to_sar(TRANSFER_LIMIT):,.2f} SAR.")
    return halalas


def read_pay_day(body: Body) -> int:
    value = body.get("pay_day")
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 31:
        raise invalid("pay_day", "pay_day must be a whole number from 1 to 31.")
    return value


def read_iban(body: Body) -> str:
    value = body.get("to_iban")
    if not isinstance(value, str) or not re.fullmatch(r"SA[0-9]{22}", value):
        raise invalid("to_iban", "to_iban must be SA followed by 22 digits.")
    return value


def read_bill_account_no(body: Body) -> str:
    value = body.get("bill_account_no")
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z]-[0-9]{6}", value):
        raise invalid("bill_account_no", "bill_account_no must look like E-123456.")
    return value


def read_date(body: Body, field: str) -> date:
    value = body.get(field)
    try:
        # fromisoformat alone would also take 20261101 and 2026-W44-7
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError:
        raise invalid(field, f"{field} must be a real date like 2026-11-30.") from None


def read_limit(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,3}", text) or not 1 <= int(text) <= 100:
        raise invalid("limit", "limit must be a whole number from 1 to 100.")
    return int(text)


# ---------------- payment dates ----------------
def due_date(year: int, month: int, pay_day: int) -> date:
    """The date on which the payment of this month runs."""
    last_day = calendar.monthrange(year, month)[1]
    day = date(year, month, min(pay_day, last_day))
    while day.weekday() in WEEKEND:
        day -= timedelta(days=1)
    return day


def first_due_on_or_after(start: date, pay_day: int) -> date:
    year, month = start.year, start.month
    while (day := due_date(year, month, pay_day)) < start:
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return day


def next_business_day(day: date) -> date:
    day += timedelta(days=1)
    while day.weekday() in WEEKEND:
        day += timedelta(days=1)
    return day
