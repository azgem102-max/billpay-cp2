"""Smoke check after Deploy to SIT: is the release alive, and does money still move correctly?

  BILLPAY_URL, BILLPAY_PASSWORD and BILLPAY_TEST_KEY as for the test suites, then: python ci/smoke.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

URL = os.environ.get("BILLPAY_URL", "http://127.0.0.1:8085").rstrip("/")


def call(method, path, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            return answer.status, json.loads(answer.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def wait_until_up(seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            status, body = call("GET", "/api/health")
            if status == 200 and body["status"] == "UP":
                return body
        except (OSError, ValueError):
            pass
        time.sleep(0.5)
    sys.exit(f"FAIL  {URL} was not up after {seconds} seconds")


def check(name, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'}  {name}  {detail}", flush=True)
    if not ok:
        sys.exit(1)


def halalas(amount):
    return round(amount * 100)


def main():
    health = wait_until_up(60)
    check("The release is up", True, f"version {health['version']}")
    status, _ = call("GET", "/api/accounts")
    check("No token, no data", status == 401, f"status {status}")

    status, body = call("POST", "/api/login", {"username": "customer001", "password": os.environ["BILLPAY_PASSWORD"]})
    check("Sign in", status == 200, f"status {status}")
    user = {"Authorization": f"Bearer {body['token']}"}
    status, accounts = call("GET", "/api/accounts", headers=user)
    check("Accounts", status == 200 and len(accounts) == 2, f"{len(accounts)} accounts")
    main_account, savings = accounts
    path = f"/api/accounts/{main_account['account_id']}/balance"
    status, before = call("GET", path, headers=user)
    check("Balance", status == 200, f"SAR {before['balance']:,.2f}")

    status, receipt = call("POST", "/api/transfers", {"from_account": main_account["account_id"], "to_iban": savings["iban"], "amount": 1.25}, user)
    check("Transfer", status == 201, receipt.get("reference", str(receipt)))
    _, after = call("GET", path, headers=user)
    check("Balance moved by the same amount", halalas(before["balance"]) - halalas(after["balance"]) == 125, f"SAR {after['balance']:,.2f}")
    status, book = call("GET", "/api/test/ledger", headers={"X-Test-Key": os.environ["BILLPAY_TEST_KEY"]})
    check("Ledger balanced", status == 200 and halalas(book["total_balance"]) + halalas(book["paid_to_billers"]) == halalas(book["opening_total"]),
          f"SAR {book.get('opening_total', 0):,.2f} in total")


if __name__ == "__main__":
    main()
