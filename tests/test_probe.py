import sqlite3

import pytest

from ledgerproof_z.probe import compare, main
from ledgerproof_z.zkool import connect, outgoing

# The columns we use from Zkool v6.40.0 (rust/src/db.rs).
SCHEMA = """
CREATE TABLE accounts(id_account INTEGER PRIMARY KEY, seed TEXT);
CREATE TABLE orchard_accounts(account INTEGER, xsk BLOB, xvk BLOB);
CREATE TABLE transactions(id_tx INTEGER PRIMARY KEY, txid BLOB, height INTEGER, account INTEGER);
CREATE TABLE outputs(id_output INTEGER PRIMARY KEY, account INTEGER, height INTEGER, tx INTEGER,
  pool INTEGER, vout INTEGER, value INTEGER, address TEXT);
CREATE TABLE memos(id_memo INTEGER PRIMARY KEY, tx INTEGER, output INTEGER, memo_text TEXT);
CREATE TABLE spends(id_note INTEGER PRIMARY KEY, tx INTEGER);
"""


def make(path, seed=None, xsk=None, outputs=(("addr-a", 5000, "rent"),)):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.execute("INSERT INTO accounts VALUES (1, ?)", (seed,))
    con.execute("INSERT INTO orchard_accounts VALUES (1, ?, x'01')", (xsk,))
    con.execute("INSERT INTO transactions VALUES (1, ?, 100, 1)", (bytes([1, 2, 3]),))
    con.execute("INSERT INTO spends VALUES (1, 1)")
    for i, (address, zats, memo) in enumerate(outputs, 1):
        con.execute("INSERT INTO outputs VALUES (?, 1, 100, 1, 3, ?, ?, ?)", (i, i, zats, address))
        con.execute("INSERT INTO memos VALUES (?, 1, ?, ?)", (i, i, memo))
    con.commit()
    con.close()
    return path


def test_go_when_view_only_sees_everything(tmp_path):
    wallet, watch = make(tmp_path / "w.db", seed="words"), make(tmp_path / "v.db")
    assert main([str(wallet), str(watch)]) == 0


def test_txid_is_shown_in_explorer_order(tmp_path):
    assert outgoing(connect(make(tmp_path / "w.db")))[0].txid == "030201"


def test_hidden_recipient_is_no_go_but_spend_stays_visible(tmp_path):
    passed, lines = compare(connect(make(tmp_path / "w.db")), connect(make(tmp_path / "v.db", outputs=())))
    assert not passed
    assert "PASS  every spending transaction is visible" in lines


@pytest.mark.parametrize("secret", [{"seed": "my secret words"}, {"xsk": b"key"}])
def test_secret_in_view_only_fails_without_printing_it(tmp_path, capsys, secret):
    wallet, watch = make(tmp_path / "w.db"), make(tmp_path / "v.db", **secret)
    assert main([str(wallet), str(watch)]) == 1
    out = capsys.readouterr().out
    assert "secret present" in out and "my secret words" not in out


def test_encrypted_or_wrong_file_is_a_clear_error(tmp_path, capsys):
    bad = tmp_path / "x.db"
    bad.write_bytes(b"not a database" * 100)
    assert main([str(bad), str(bad)]) == 2
    assert "password" in capsys.readouterr().out


def test_database_is_opened_read_only(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        connect(make(tmp_path / "w.db")).execute("DELETE FROM outputs")
