import http.client
import json
import re
import sqlite3
import threading

import pytest

from evals.synthetic import wallet
from ledgerproof_z import example
from ledgerproof_z.web import serve
from ledgerproof_z.zkool import connect, secret_fields


@pytest.fixture
def site(tmp_path):
    folder = tmp_path / "server"
    folder.mkdir()
    server = serve(folder)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, body=None, host=None, token="real"):
        con = http.client.HTTPConnection("127.0.0.1", server.server_port)
        headers = {"Host": host or f"127.0.0.1:{server.server_port}"}
        if token:
            headers["X-Token"] = ask.token if token == "real" else token
        con.request(method, path, body, headers)
        answer = con.getresponse()
        data = answer.read().decode()
        con.close()
        return answer.status, data, dict(answer.getheaders())

    ask.token, ask.folder, ask.host = "", folder, f"127.0.0.1:{server.server_port}"
    ask.token = re.search(r'TOKEN = "([^"]+)"', ask("GET", "/")[1])[1]
    yield ask
    server.shutdown()
    server.server_close()


def check(site, report, wallet_id="example"):
    status, data, _ = site("POST", "/check", json.dumps({"wallet": wallet_id, "report": report}))
    return status, json.loads(data)


@pytest.mark.parametrize("wallet_id,hidden", [("example", "3.2 TAZ"), ("testnet", "0.015 TAZ")])
@pytest.mark.parametrize("name,clean,verdicts,missing", [
    ("Honest", True, {"PROVEN"}, False),
    ("Hide a payment", False, {"PROVEN"}, True),
    ("Inflate the rent", False, {"PROVEN", "CONTRADICTED"}, False),
    ("Claim one twice", False, {"PROVEN", "NOT_FOUND"}, False),
    ("Pay yourself", False, {"PROVEN", "CONTRADICTED"}, False),
])
def test_every_button_of_both_wallets(site, wallet_id, hidden, name, clean, verdicts, missing):
    status, got = check(site, example.REPORTS[wallet_id][name], wallet_id)
    assert status == 200 and got["clean"] is clean
    assert {v for v, _ in got["rows"]} == verdicts and got["missing"] == (hidden if missing else "")
    assert not any(name in got["public"] for name in ("Pixel Studio", "Landlord", "utest1"))


def test_page_has_no_outside_links_and_a_strict_policy(site):
    _, html, headers = site("GET", "/")
    assert not re.search(r"https?://|@import|<link|src=", html) and not re.search("__[A-Z]+__", html)
    assert "default-src 'none'" in headers["Content-Security-Policy"]


def test_other_sites_cannot_use_the_server(site):
    assert site("GET", "/", host="evil.example")[0] == 403
    assert site("POST", "/check", "{}", host="evil.example:80")[0] == 403
    assert site("POST", "/check", "{}", token=None)[0] == 403
    assert site("POST", "/check", "{}", token="wrong")[0] == 403


def test_oversized_upload_is_refused_before_reading(site):
    assert _huge(site) == 413


def _huge(site):
    """Announce 1 GB but send nothing: the server must answer 413 without waiting for the body."""
    import socket
    host = re.search(r"127\.0\.0\.1:(\d+)", site.host)[1]
    with socket.create_connection(("127.0.0.1", int(host)), timeout=5) as sock:
        sock.sendall((f"POST /wallet HTTP/1.1\r\nHost: 127.0.0.1:{host}\r\nX-Token: {site.token}\r\n"
                      "Content-Length: 1000000000\r\n\r\n").encode())
        return int(sock.recv(64).split()[1])


def test_bad_input_gets_a_clear_answer(site):
    for body in ("not json", "[]", "{}", '{"wallet":"../x","report":"a"}', '{"wallet":"example","report":5}'):
        assert site("POST", "/check", body)[0] == 422
    status, got = check(site, example.REPORTS["example"]["Honest"].replace("City Space,", "City, Space,"))
    assert status == 422 and "line 2" in got["error"]
    assert site("GET", "/../web.py")[0] == 404


def test_upload_a_view_only_wallet(site, tmp_path):
    path = wallet(tmp_path / "mine.db", [(2, [("rent", 2000, False)])])
    status, data, _ = site("POST", "/wallet", path.read_bytes())
    assert status == 200 and json.loads(data)["network"] == "test"
    assert check(site, "date,payee,address,amount_zec\n", json.loads(data)["id"])[1]["clean"] is False


def test_wallet_that_can_spend_is_refused_and_deleted(site, tmp_path):
    path = wallet(tmp_path / "hot.db", [])
    con = sqlite3.connect(path)
    con.execute("UPDATE accounts SET seed = 'synthetic seed words'")
    con.commit()
    con.close()
    status, data, _ = site("POST", "/wallet", path.read_bytes())
    assert status == 422 and "can spend" in data and "synthetic" not in data
    assert [p.name for p in site.folder.glob("*.db")] == ["example.db"]


def test_upload_of_another_file_is_refused(site):
    status, data, _ = site("POST", "/wallet", b"hello")
    assert status == 422 and "This file is not readable" in data
    assert [p.name for p in site.folder.glob("*.db")] == ["example.db"]


def test_published_testnet_wallet_cannot_spend():
    con = connect(example.TESTNET / "watch.db")
    assert secret_fields(con) == []
    con.close()
