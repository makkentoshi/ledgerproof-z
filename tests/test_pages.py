"""The public page must not leak, and no page may run or load anything."""

import hashlib
import re
from datetime import date

import pytest

from ledgerproof_z.__main__ import main
from evals.synthetic import receiver, txid, unified, wallet
from tests.test_audit import BASE, HEADER, HONEST, row, zec

HIDDEN = row(2, "rent", 2000, "Rent", payee="Landlord Ltd") + row(2, "design", 1000, "Logo", payee="Ann Designer")


@pytest.fixture
def pages(tmp_path, capsys):
    def go(report, payments=BASE, args=(), **options):
        db, csv, out = tmp_path / "w.db", tmp_path / "r.csv", tmp_path / "out"
        db.unlink(missing_ok=True)
        wallet(db, payments, **options)
        csv.write_bytes((HEADER + report).encode())
        assert main([str(db), str(csv), "--out", str(out), *args]) in (0, 1)
        capsys.readouterr()
        return [(out / f"{n}.html").read_text(encoding="utf-8") for n in ("full", "public")]
    return go


def test_public_page_has_no_private_value(pages):
    # Rent is 2300 here: 2000 would equal the fee total, which is public.
    pays = [(2, [("rent", 2300, "Rent"), ("design", 1000, "Logo")]), BASE[1]]
    full, public = pages(HIDDEN.replace(zec(2000), zec(2300)), pays)
    private = ["Landlord", "Ann Designer", "Rent", "Logo", "Consulting", "2026-12-0", "December 2,"]
    for who, zats in (("rent", 2300), ("design", 1000), ("shadow", 1500), ("SELF", 93200)):
        private += [unified(who)[:20], unified(who, extra=True)[:20], receiver(who).hex()[:16]]
        if who != "SELF":
            private += [zec(zats), zec(zats).rstrip("0") + " "]
    private += [txid(2)[:12], txid(3)[:12]]
    assert [p for p in private if p in public] == []
    assert "Landlord Ltd" in full and txid(3) in full and unified("shadow") in full


def test_salt_stays_private_and_opens_the_commitment(pages):
    full, public = pages(HIDDEN)
    salt = re.search(r"Salt \(keep private\)</dt><dd><code>([0-9a-f]{32})<", full)[1]
    report_id = re.search(r"Report ID</dt><dd><code>([0-9a-f]{64})<", public)[1]
    data = (HEADER + HIDDEN).encode()
    assert salt not in public and hashlib.sha256(data).hexdigest() not in public
    assert hashlib.sha256(bytes.fromhex(salt) + data).hexdigest() == report_id


def test_undeclared_total_is_public_only_on_request(pages):
    assert "0.000015 TAZ" not in pages(HIDDEN)[1]
    assert "0.000015 TAZ" in pages(HIDDEN, args=["--show-undeclared"])[1]


def test_few_payments_hide_the_totals(pages):
    _, public = pages(row(2, "rent", 2000), [(2, [("rent", 2000, "")])])
    assert "Totals are hidden" in public and "TAZ" not in public


def test_chosen_period_is_public_but_payment_days_are_not(pages):
    _, public = pages(HIDDEN)
    assert "Period: December 2026." in public
    _, public = pages(HIDDEN, args=["--from", "2026-12-01", "--to", "2026-12-31"])
    assert "Period: 2026-12-01 to 2026-12-31." in public


def test_hostile_text_stays_text(pages):
    evil = '<script>alert(1)</script><img src=x onerror=alert(1)>"‮'
    pays = [(2, [("rent", 2000, evil)]), (3, [("x", 900, evil)])]
    for page in pages(row(2, "rent", 2000, payee="<b>bold</b>"), pays):
        assert "<script" not in page and "<img" not in page and "<b>bold" not in page and "‮" not in page


def test_pages_load_nothing_from_outside(pages):
    for page in pages(HONEST):
        assert "default-src 'none'" in page
        assert not re.search(r"https?://|@import|url\(|<link|<script|src=", page)


def test_headlines(pages):
    full, public = pages(HIDDEN)
    assert "0.000015 TAZ left the wallet. The report is silent." in full and "does not match the wallet." in public
    full, public = pages(HONEST)
    assert "Every payment is in the report." in full and "The report matches the wallet." in public
    full, public = pages(HIDDEN, unreadable=(3,))
    assert "recipient is unreadable" in full and "does not add up" in public and "does not match" in public


def test_empty_wallet_still_makes_pages(pages):
    full, public = pages("", [], args=["--from", "2027-01-01"])
    assert "<h1>" in full and "<h1>" in public


def test_block_hash_is_in_explorer_order(pages):
    assert "ab" * 31 + "01" in pages(HONEST)[1]
