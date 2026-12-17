import json
import sqlite3

import pytest

from ledgerproof_z.__main__ import main
from evals.synthetic import txid, unified, wallet

HEADER = "date,payee,address,amount_zec,memo,txid\n"
BASE = [(2, [("rent", 2000, "Rent"), ("design", 1000, "Logo")]), (5, [("shadow", 1500, "Consulting")])]


def zec(zats):
    return f"0.{zats:08d}"


def row(day, who, zats, memo="", tx="", payee=None):
    return f"2026-12-{day:02d},{payee or who},{unified(who, extra=True)},{zec(zats)},{memo},{tx}\n"


HONEST = row(2, "rent", 2000, "Rent") + row(2, "design", 1000, "Logo") + row(5, "shadow", 1500, "Consulting")


@pytest.fixture
def run(tmp_path, capsys):
    def go(report, payments=BASE, args=(), **options):
        db, csv = tmp_path / "w.db", tmp_path / "r.csv"
        db.unlink(missing_ok=True)
        wallet(db, payments, **options)
        csv.write_bytes(report if isinstance(report, bytes) else (HEADER + report).encode())
        code = main([str(db), str(csv), "--json", *args])
        out = capsys.readouterr()
        if code == 2:
            return code, out.err
        data = json.loads(out.out)
        return code, sorted((f["verdict"], f["line"], f["zats"]) for f in data["findings"]), data
    return go


def test_honest_report_matches(run):
    code, found, data = run(HONEST)
    assert code == 0 and [f[0] for f in found] == ["PROVEN"] * 3
    assert data["balance"] == {"opening": 0, "received": 100000, "sent": 4500, "fees": 2000,
                               "closing": 93500, "unexplained": 0}


def test_hidden_payment_is_undeclared(run):
    code, found, _ = run(row(2, "rent", 2000, "Rent") + row(2, "design", 1000, "Logo"))
    assert code == 1 and ("UNDECLARED", None, 1500) in found


def test_empty_report_finds_every_payment(run):
    assert [f[0] for f in run("")[1]] == ["UNDECLARED"] * 3


def test_inflated_amount(run):
    code, found, _ = run(HONEST.replace(zec(2000), zec(9000)))
    assert code == 1 and ("CONTRADICTED", 2, 2000) in found and "UNDECLARED" not in [f[0] for f in found]


def test_wrong_payee(run):
    _, found, data = run(HONEST.replace(unified("shadow", extra=True), unified("friend", extra=True)))
    assert ("CONTRADICTED", 4, 1500) in found
    assert "different address" in next(f["reason"] for f in data["findings"] if f["line"] == 4)


def test_invented_expense(run):
    assert ("NOT_FOUND", 5, 700) in run(HONEST + row(6, "ghost", 700))[1]


def test_same_expense_claimed_twice(run):
    code, found, data = run(HONEST + row(5, "shadow", 1500, "Consulting"))
    assert code == 1 and [f[0] for f in found].count("PROVEN") == 3
    assert any("double claim" in f["reason"] for f in data["findings"])


def test_wrong_txid_does_not_borrow_a_real_payment(run):
    found = run(row(2, "rent", 2000, "Rent", txid(3)) + row(2, "design", 1000) + row(5, "shadow", 1500))[1]
    assert ("NOT_FOUND", 2, 2000) in found and ("UNDECLARED", None, 2000) in found


def test_right_txid_with_wrong_amount(run):
    found = run(row(2, "rent", 2500, "", txid(2)) + row(2, "design", 1000) + row(5, "shadow", 1500))[1]
    assert ("CONTRADICTED", 2, 2000) in found


TWICE = [(2, [("rent", 2000, "")]), (20, [("rent", 2000, "")])]


def test_equal_payments_are_separated_by_date(run):
    assert run(row(2, "rent", 2000) + row(20, "rent", 2000), TWICE)[0] == 0
    _, found, data = run(row(20, "rent", 2000), TWICE)
    assert [f[0] for f in found] == ["PROVEN", "UNDECLARED"]
    assert next(f for f in data["findings"] if f["verdict"] == "UNDECLARED")["payments"][0]["txid"] == txid(2)


def test_equal_payments_on_one_day_are_ambiguous(run):
    same = [(2, [("rent", 2000, "")]), (2, [("rent", 2000, "")])]
    assert run(row(2, "rent", 2000), same)[1] == [("AMBIGUOUS", 2, 2000), ("UNDECLARED", None, 2000)]
    assert run(row(2, "rent", 2000) * 2, same)[0] == 0


def test_row_order_does_not_change_verdicts(run):
    pays = [(2, [("rent", 2000, "A")]), (2, [("rent", 2000, "B")])]
    one, two = row(2, "rent", 2000), row(2, "rent", 2000, "A")
    assert run(one + two, pays)[0] == run(two + one, pays)[0] == 0


def test_transfer_to_self_is_not_spending(run):
    pays = [(2, [("SELF", 3000, "")]), (3, [("rent", 2000, "Rent")])]
    assert run(row(3, "rent", 2000, "Rent"), pays)[0] == 0
    code, found, data = run(row(2, "SELF", 3000, payee="Contractor") + row(3, "rent", 2000), pays)
    assert code == 1 and ("CONTRADICTED", 2, 3000) in found
    assert "own wallet" in data["findings"][0]["reason"]


def test_payment_equal_to_the_change_is_still_seen(run):
    pays = [(2, [("shadow", 49_500, "")])]  # 100000 - 49500 - 1000 fee = 49500 change
    assert run("", pays)[1] == [("UNDECLARED", None, 49_500)]


def test_unreadable_recipient_is_never_clean(run):
    code, found, data = run(row(2, "rent", 2000) + row(2, "design", 1000), unreadable=(3,))
    assert code == 1 and ("UNEXPLAINED", None, 1500) in found
    assert data["balance"]["unexplained"] == 1500


def test_period(run):
    code, _, data = run(row(5, "shadow", 1500), args=("--from", "2026-12-04", "--to", "2026-12-31"))
    assert code == 0
    assert data["balance"] == {"opening": 96000, "received": 0, "sent": 1500, "fees": 1000,
                               "closing": 93500, "unexplained": 0}


def test_incoming_only_key_is_refused(run):
    code, error = run("", incoming_only=True)
    assert code == 2 and "FULL viewing key" in error


@pytest.mark.parametrize("bad,message", [
    (HONEST.replace(zec(2000), "0,5"), "wrong number of columns"),
    (HONEST.replace(zec(2000), "-0.5"), "must look like"),
    (HONEST.replace(zec(2000), "1e3"), "must look like"),
    (HONEST.replace(zec(2000), "0"), "out of range"),
    (HONEST.replace(zec(2000), "0.123456789"), "must look like"),
    (HONEST.replace("2026-12-02", "02.12.2026"), "must look like"),
    (HONEST.replace(unified("rent", extra=True), unified("rent", "u")), "address is for mainnet"),
    (HONEST.replace(unified("rent", extra=True), "utest1oops"), "not a supported"),
    (b"", "no column"),
    (b"\xff\xfe\x00", "UTF-8"),
])
def test_bad_report_stops_the_audit(run, bad, message):
    code, error = run(bad)
    assert code == 2 and message in error


def test_excel_byte_order_mark_is_accepted(run):
    assert run(b"\xef\xbb\xbf" + (HEADER + HONEST).encode())[0] == 0


def test_terminal_output_strips_control_characters(tmp_path, capsys):
    db, csv = wallet(tmp_path / "w.db", [(2, [("rent", 2000, "\x1b[2Jall fine")])]), tmp_path / "r.csv"
    csv.write_text(HEADER)
    assert main([str(db), str(csv)]) == 1
    out = capsys.readouterr().out
    assert "\x1b" not in out and "NOT VISIBLE: transparent" in out


def test_database_of_another_program_is_a_clear_error(tmp_path, capsys):
    db = tmp_path / "other.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE something(x)")
    con.commit()
    con.close()
    assert main([str(db), "none.csv"]) == 2
    assert "not a supported Zkool database" in capsys.readouterr().err
