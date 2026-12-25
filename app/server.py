"""BillPay 2.0, a practice banking app. Python standard library only.

Run:  python app/server.py   then open http://127.0.0.1:8085
The rules are in docs/contract.md. This file does HTTP, routes.py answers, bank.py moves the money.
"""
import hmac
import json
import os
import signal
import sqlite3
import sys
import traceback
from decimal import Decimal
from functools import cached_property
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, NoReturn
from urllib.parse import parse_qsl, unquote, urlsplit

import db
from auth import tokens
from routes import CUSTOMER, ROUTES, TEST, VERSION, Request, Route
from rules import ApiError

HOST = os.environ.get("BILLPAY_HOST") or "127.0.0.1"
PORT = int(os.environ.get("BILLPAY_PORT") or 8085)
TEST_KEY = os.environ.get("BILLPAY_TEST_KEY", "")
WEB = db.HERE / "web"
LARGEST_BODY = 64 * 1024
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
                 ".ico": "image/x-icon", ".woff2": "font/woff2", ".json": "application/json"}
ACTIVE_ROUTES = [r for r in ROUTES if r.access != TEST or TEST_KEY]


def find_route(method: str, path: str) -> tuple[Route, str]:
    matches = [(route, m) for route in ACTIVE_ROUTES if (m := route.path.fullmatch(path))]
    if not matches:
        raise ApiError(404, "NOT_FOUND", "There is nothing at this address.")
    for route, match in matches:
        if route.method == method:
            return route, match[1] if match.groups() else ""
    raise ApiError(405, "METHOD_NOT_ALLOWED", f"{method} is not possible here.")


def refuse_constant(name: str) -> NoReturn:
    raise ValueError(f"{name} is not JSON")   # Python would accept NaN and Infinity


def parse_json(raw: bytes) -> dict[str, Any]:
    try:
        body = json.loads(raw, parse_float=Decimal, parse_constant=refuse_constant)
    except (ValueError, ArithmeticError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise ApiError(400, "MALFORMED_JSON", "The body must be one JSON object.")
    return body


class Handler(BaseHTTPRequestHandler):
    """One object, one thread and one database connection for each client connection."""

    protocol_version = "HTTP/1.1"    # keep the connection open between requests
    timeout = 60                     # seconds without a request before we close it
    wbufsize = -1                    # headers and body leave in one packet, two would cost 40 ms each time
    disable_nagle_algorithm = True

    @cached_property
    def con(self) -> sqlite3.Connection:
        return db.connect()

    def finish(self) -> None:
        super().finish()
        if "con" in self.__dict__:
            self.con.close()

    def answer(self) -> None:
        raw = self.read_body()       # always, or the rest of it would look like the next request
        url = urlsplit(self.path)
        try:
            if raw is None:
                raise ApiError(400, "MALFORMED_JSON", "The body is too large or has no valid Content-Length.")
            if url.path.startswith("/api/"):
                self.send_json(*self.call_api(url.path, url.query, raw))
            else:
                self.send_file(unquote(url.path))
        except ApiError as error:
            self.send_api_error(error)
        except Exception:
            traceback.print_exc()
            self.send_api_error(ApiError(500, "INTERNAL_ERROR", "Something went wrong on our side."))

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = answer

    def read_body(self) -> bytes | None:
        length = self.headers.get("Content-Length", "0")
        if "Transfer-Encoding" in self.headers or not length.isdecimal() or int(length) > LARGEST_BODY:
            self.close_connection = True   # we do not know where the next request starts
            return None
        return self.rfile.read(int(length))

    def call_api(self, path: str, query: str, raw: bytes) -> tuple[int, Any]:
        route, path_value = find_route(self.command, path)
        request = Request(lambda: self.con, self.headers, path_value, dict(parse_qsl(query, keep_blank_values=True)))
        if route.access == TEST and not hmac.compare_digest(self.headers.get("X-Test-Key", "").encode(),
                                                            TEST_KEY.encode()):
            raise ApiError(401, "UNAUTHORIZED", "The X-Test-Key header is missing or wrong.")
        if route.access == CUSTOMER:
            scheme, _, request.token = self.headers.get("Authorization", "").partition(" ")
            customer_id = tokens.customer(request.token) if scheme == "Bearer" else None
            if customer_id is None:
                raise ApiError(401, "UNAUTHORIZED", "Sign in first. The token is missing, wrong or too old.")
            request.customer_id = customer_id
        if route.reads_body:
            if self.headers.get_content_type() != "application/json":
                raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Send the body as application/json.")
            request.body = parse_json(raw)
        return route.function(request)

    def send_file(self, path: str) -> None:
        # We compare the path with a list of our own files and never open what the client typed,
        # so ../ and its many spellings lead nowhere.
        files = {"/" + f.relative_to(WEB).as_posix(): f for f in WEB.rglob("*") if f.is_file()}
        file = files.get("/index.html" if path == "/" else path)
        if file is None:
            raise ApiError(404, "NOT_FOUND", "There is nothing at this address.")
        if self.command not in ("GET", "HEAD"):
            raise ApiError(405, "METHOD_NOT_ALLOWED", f"{self.command} is not possible here.")
        self.send(200, file.read_bytes(), CONTENT_TYPES.get(file.suffix, "application/octet-stream"))

    def send_json(self, status: int, data: Any) -> None:
        self.send(status, b"" if status == 204 else json.dumps(data).encode(), "application/json")

    def send_api_error(self, error: ApiError) -> None:
        details = {"code": error.code, "message": error.message}
        if error.field:
            details["field"] = error.field
        self.send_json(error.status, {"error": details})

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """For what http.server refuses by itself, before answer() runs. Its own version sends an HTML page."""
        self.close_connection = True
        if code == 501:
            self.send_api_error(ApiError(405, "METHOD_NOT_ALLOWED", f"{self.command} is not possible here."))
        else:
            self.send_api_error(ApiError(code, "BAD_REQUEST", "This is not a valid HTTP request."))

    def send(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        if status != 204:            # 204 has no body and must not say that it has one
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def end_headers(self) -> None:
        self.send_header("X-App-Version", VERSION)
        super().end_headers()

    def version_string(self) -> str:
        return f"BillPay/{VERSION}"  # the default also tells the Python version


class Server(ThreadingHTTPServer):
    request_queue_size = 128         # clients that may wait at the door. The default 5 refuses some under load


def stop(signum: int, frame: object) -> NoReturn:
    # Without this a container ignores SIGTERM for 10 seconds. A normal exit also lets coverage save its data.
    raise SystemExit(0)


def main() -> None:
    if not os.environ.get("BILLPAY_PASSWORD"):
        sys.exit("BILLPAY_PASSWORD is not set. It is the password of every test customer, for example:\n"
                 "  BILLPAY_PASSWORD=... python app/server.py")
    signal.signal(signal.SIGTERM, stop)
    con = db.connect()
    db.rebuild(con)
    con.close()
    with Server((HOST, PORT), Handler) as server:
        print(f"BillPay {VERSION} on http://{HOST}:{PORT}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
