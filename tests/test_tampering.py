"""A treasurer edits the wallet file before handing it over. Edits that move money must break the audit.

Each spending transaction must add up: notes spent = change received + payments + fee.
Editing a payment without also forging the wallet's own notes leaves a gap that shows.
"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from ledgerproof_z.audit import PROVEN, UNEXPLAINED, is_clean
from ledgerproof_z.check import check

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "testnet"
CONSULTANT = 1_500_000  # the payment left out of hidden.csv


@pytest.fixture
def forged(tmp_path):
    def edit(*statements):
        db = tmp_path / "watch.db"
        shutil.copy(EXAMPLE / "watch.db", db)
        with closing(sqlite3.connect(db)) as con, con:
            for sql in statements:
                con.execute(sql)
        return db
    return edit


def test_untouched_wallet_matches_the_honest_report():
    findings, wallet = check(EXAMPLE / "watch.db", EXAMPLE / "honest.csv")
    assert is_clean(findings, wallet)
    assert {f.verdict for f in findings} == {PROVEN}


def test_deleting_the_hidden_payment_leaves_a_gap(forged):
    db = forged(f"DELETE FROM outputs WHERE value = {CONSULTANT}")
    findings, wallet = check(db, EXAMPLE / "hidden.csv")
    assert not is_clean(findings, wallet)
    assert [(f.verdict, f.zats) for f in findings if f.verdict == UNEXPLAINED] == [(UNEXPLAINED, CONSULTANT)]


def test_lowering_a_payment_leaves_a_gap(forged):
    db = forged("UPDATE outputs SET value = 1000000 WHERE value = 2000000")
    findings, wallet = check(db, EXAMPLE / "honest.csv")
    assert not is_clean(findings, wallet)
    assert any(f.verdict == UNEXPLAINED and f.zats == 1_000_000 for f in findings)


def test_raising_a_payment_to_fit_an_inflated_report_is_caught(forged):
    db = forged("UPDATE outputs SET value = 3000000 WHERE value = 2000000")
    findings, wallet = check(db, EXAMPLE / "inflated.csv")
    assert not is_clean(findings, wallet)


def test_moving_a_payment_to_another_address_is_caught(forged):
    db = forged(f"UPDATE outputs SET value = value + {CONSULTANT} WHERE value = 1000000",
                f"DELETE FROM outputs WHERE value = {CONSULTANT}")
    findings, wallet = check(db, EXAMPLE / "hidden.csv")
    assert not is_clean(findings, wallet)


def test_hiding_a_whole_payment_in_the_fee_is_caught(forged):
    """Found by a Build Weekend judge: the books balance, but no wallet pays a fee like this."""
    db = forged(f"UPDATE transactions SET fee = fee + {CONSULTANT} "
                f"WHERE id_tx = (SELECT tx FROM outputs WHERE value = {CONSULTANT})",
                f"DELETE FROM outputs WHERE value = {CONSULTANT}")
    findings, wallet = check(db, EXAMPLE / "hidden.csv")
    assert not is_clean(findings, wallet)
    assert wallet.unexplained > 0.99 * CONSULTANT
    assert [f.verdict for f in findings if f.verdict != PROVEN] == [UNEXPLAINED]


def test_an_ordinary_or_generous_fee_is_not_accused(forged):
    db = forged("UPDATE transactions SET fee = 10000 WHERE id_tx = 5",
                "UPDATE notes SET value = value - 8000 WHERE tx = 5 AND value = 300000")
    findings, wallet = check(db, EXAMPLE / "honest.csv")
    assert is_clean(findings, wallet)


def test_known_limit_payee_edited_in_the_file_and_in_the_report(forged, tmp_path):
    """Not caught, and SECURITY.md says so. Only a wallet built from the chain settles who was paid."""
    db = forged("UPDATE outputs SET address = (SELECT address FROM outputs WHERE value = 1000000) "
                f"WHERE value = {CONSULTANT}")
    with closing(sqlite3.connect(db)) as con:
        payee, = con.execute(f"SELECT address FROM outputs WHERE value = {CONSULTANT}").fetchone()
    lines = (EXAMPLE / "honest.csv").read_text(encoding="utf-8").splitlines()
    cells = [line.split(",") for line in lines]
    row, = [c for c in cells if c[3] == "0.015"]
    row[2] = payee
    report = tmp_path / "report.csv"
    report.write_text("\n".join(map(",".join, cells)), encoding="utf-8")
    assert is_clean(*check(db, report))


def test_deleting_a_whole_transaction_is_refused(forged):
    db = forged("DELETE FROM transactions WHERE id_tx = (SELECT tx FROM outputs WHERE value = 1500000)")
    with pytest.raises(ValueError, match="incomplete"):
        check(db, EXAMPLE / "hidden.csv")


def test_audit_never_writes_to_the_wallet(forged):
    db = forged()
    before = db.read_bytes()
    check(db, EXAMPLE / "hidden.csv")
    assert db.read_bytes() == before


def test_spending_less_than_the_note_held_is_refused(forged):
    db = forged(f"DELETE FROM outputs WHERE value = {CONSULTANT}",
                f"UPDATE spends SET value = value + {CONSULTANT} "
                "WHERE tx = (SELECT tx FROM outputs WHERE value = 1000000)")
    with pytest.raises(ValueError, match="does not add up"):
        check(db, EXAMPLE / "hidden.csv")


def test_spend_of_a_note_that_does_not_exist_is_refused(forged):
    db = forged("UPDATE spends SET id_note = 999 WHERE id_note = (SELECT min(id_note) FROM spends)")
    with pytest.raises(ValueError, match="does not add up"):
        check(db, EXAMPLE / "hidden.csv")


def test_a_wrong_date_is_shown_but_not_accused(tmp_path):
    report = tmp_path / "report.csv"
    report.write_text((EXAMPLE / "honest.csv").read_text(encoding="utf-8").replace("2026-12-16", "2026-11-01"),
                      encoding="utf-8")
    findings, wallet = check(EXAMPLE / "watch.db", report)
    assert is_clean(findings, wallet)
    assert all("paid on 2026-12-16, report says 2026-11-01" in f.reason for f in findings)
