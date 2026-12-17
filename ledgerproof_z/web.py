"""The web page: python -m ledgerproof_z.web

It runs on this computer only and loads nothing from the internet. Wallet files stay in a
temporary folder that is deleted when the program stops.
"""

import argparse
import json
import secrets
import sqlite3
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import example
from .audit import is_clean
from .check import check
from .page import CSS, amount, full_page, public_page
from .public import make_anchors, public_facts
from .wallet import load, network
from .zkool import connect, secret_fields

MAX_BYTES = 64 * 1024 * 1024
APP = Path(__file__).with_name("app.html")


class App:
    """State of one running program: its folder, its token and the wallets it was given."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.token = secrets.token_urlsafe(24)
        self.wallets = {"example": example.build(self.folder / "example.db"), "testnet": example.TESTNET / "watch.db"}

    def page(self, nonce):
        data = json.dumps(example.REPORTS).replace("<", "\\u003c")
        html = APP.read_text(encoding="utf-8")
        for name, value in (("CSS", CSS), ("REPORTS", data), ("TOKEN", self.token), ("NONCE", nonce)):
            html = html.replace(f"__{name}__", value)
        return html

    def add_wallet(self, data):
        """Keep an uploaded wallet only if it is view-only and readable."""
        wallet_id = secrets.token_hex(8)
        path = self.folder / f"{wallet_id}.db"
        path.write_bytes(data)
        try:
            con = connect(path)
            try:
                if secret_fields(con):
                    raise ValueError("This wallet can spend money. The file was deleted. Use a view-only wallet.")
                facts = load(con)
                info = {"id": wallet_id, "network": network(con), "blocks": [facts.scanned_from, facts.synced_to]}
            finally:
                con.close()
        except (ValueError, sqlite3.Error) as exc:
            path.unlink(missing_ok=True)
            raise ValueError(str(exc).replace(path.name, "This file") if isinstance(exc, ValueError) else
                             "This is not a supported Zkool database.") from None
        self.wallets[wallet_id] = path
        return info

    def check(self, request):
        wallet_path = self.wallets.get(request.get("wallet"))
        text = request.get("report")
        if not wallet_path or not isinstance(text, str):
            raise ValueError("Choose a wallet and a report.")
        with tempfile.TemporaryDirectory(dir=self.folder) as folder:
            path = Path(folder) / "report.csv"
            path.write_bytes(text.encode("utf-8"))
            findings, wallet = check(wallet_path, path)
            anchors = make_anchors(wallet, path.read_bytes())
        rows = sorted((f for f in findings if f.row), key=lambda f: f.row.line)
        return {
            "clean": is_clean(findings, wallet),
            "rows": [[f.verdict, f.reason] for f in rows],
            "missing": amount(sum(f.zats for f in findings if not f.row), wallet.network)
            if any(not f.row for f in findings) else "",
            "full": full_page(findings, wallet, anchors),
            "public": public_page(public_facts(findings, wallet, anchors)),
        }


def handler(app, hosts):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if not self._local():
                return
            if self.path != "/":
                return self._send(404, b"Not found", "text/plain")
            nonce = secrets.token_urlsafe(16)
            self._send(200, app.page(nonce).encode("utf-8"), "text/html; charset=utf-8", (
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; connect-src 'self'; "
                "frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"))

        def do_POST(self):
            if not self._local():
                return
            if not secrets.compare_digest(self.headers.get("X-Token", "").encode(), app.token.encode()):
                return self._json(403, {"error": "Reload the page and try again."})
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or int(length) > MAX_BYTES:
                self.close_connection = True
                return self._json(413, {"error": "The file is larger than 64 MB."})
            body = self.rfile.read(int(length))
            try:
                if self.path == "/wallet":
                    return self._json(200, app.add_wallet(body))
                if self.path == "/check":
                    request = json.loads(body)
                    return self._json(200, app.check(request if isinstance(request, dict) else {}))
            except (ValueError, sqlite3.Error) as exc:
                return self._json(422, {"error": str(exc)})
            self._json(404, {"error": "Not found"})

        def _local(self):
            """Refuse other host names, so a web site cannot reach this server through DNS tricks."""
            if self.headers.get("Host") in hosts:
                return True
            self._send(403, b"Open this page as http://127.0.0.1", "text/plain")
            return False

        def _json(self, status, value):
            self._send(status, json.dumps(value).encode("utf-8"), "application/json")

        def _send(self, status, body, kind, policy="default-src 'none'"):
            self.send_response(status)
            for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))),
                                ("Content-Security-Policy", policy), ("X-Content-Type-Options", "nosniff"),
                                ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    return Handler


def serve(folder, port=0):
    """Create the server on this computer only. Port 0 takes any free port."""
    hosts = set()
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(App(folder), hosts))
    hosts |= {f"{name}:{server.server_port}" for name in ("127.0.0.1", "localhost")}
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ledgerproof_z.web", description=__doc__)
    parser.add_argument("--port", type=int, default=8620)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, serve(folder, args.port) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"LedgerProof Z: {url}  (Ctrl+C stops it)", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    main()
