"""Synthetic addresses and a synthetic Zkool database. Nothing here is a real wallet."""

import hashlib
import sqlite3

from ledgerproof_z.address import BECH32M, CHARSET, ORCHARD
from ledgerproof_z.audit import zec

SCHEMA = """
CREATE TABLE props(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE accounts(id_account INTEGER PRIMARY KEY, seed TEXT, birth INTEGER);
CREATE TABLE transparent_accounts(account INTEGER, xsk BLOB, xvk BLOB, ivk BLOB);
CREATE TABLE sapling_accounts(account INTEGER, xsk BLOB, xvk BLOB, ivk BLOB);
CREATE TABLE orchard_accounts(account INTEGER, xsk BLOB, xvk BLOB, ivk BLOB);
CREATE TABLE transparent_address_accounts(account INTEGER, address TEXT, sk BLOB);
CREATE TABLE sync_heights(account INTEGER, pool INTEGER, height INTEGER);
CREATE TABLE headers(account INTEGER, height INTEGER, hash BLOB, time INTEGER);
CREATE TABLE transactions(id_tx INTEGER PRIMARY KEY, txid BLOB, height INTEGER, account INTEGER,
  time INTEGER, fee INTEGER);
CREATE TABLE notes(id_note INTEGER PRIMARY KEY, account INTEGER, tx INTEGER, pool INTEGER,
  value INTEGER, diversifier BLOB, id_asset INTEGER);
CREATE TABLE spends(id_note INTEGER PRIMARY KEY, account INTEGER, tx INTEGER, value INTEGER);
CREATE TABLE outputs(id_output INTEGER PRIMARY KEY, account INTEGER, height INTEGER, tx INTEGER,
  pool INTEGER, vout INTEGER, value INTEGER, address TEXT);
CREATE TABLE memos(id_memo INTEGER PRIMARY KEY, output INTEGER, memo_text TEXT);
"""
DAY0 = 1796083200  # 2026-12-01 00:00 UTC
FEE = 1000


def receiver(name):
    return hashlib.blake2b(name.encode(), digest_size=43).digest()


def unified(name, hrp="utest", extra=False):
    """Encode a unified address. `extra` adds a Sapling receiver, like a full wallet address."""
    parts = ([(2, receiver(name + "/sapling"))] if extra else []) + [(ORCHARD, receiver(name))]
    raw = b"".join(bytes([kind, len(v)]) + v for kind, v in parts) + hrp.encode().ljust(16, b"\0")
    left = min(64, len(raw) // 2)
    right = len(raw) - left
    h = lambda i, u: hashlib.blake2b(u, digest_size=left, person=b"UA_F4Jumble_H" + bytes([i, 0, 0])).digest()
    g = lambda i, u: b"".join(
        hashlib.blake2b(u, person=b"UA_F4Jumble_G" + bytes([i]) + j.to_bytes(2, "little")).digest()
        for j in range((right + 63) // 64))[:right]
    xor = lambda p, q: bytes(m ^ n for m, n in zip(p, q))
    a, b = raw[:left], raw[left:]
    x = xor(b, g(0, a))
    y = xor(a, h(0, x))
    d = xor(x, g(1, y))
    data = xor(y, h(1, d)) + d
    bits = "".join(f"{byte:08b}" for byte in data)
    bits += "0" * (-len(bits) % 5)
    values = [int(bits[i:i + 5], 2) for i in range(0, len(bits), 5)]
    check = 1
    for value in [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + values + [0] * 6:
        top, check = check >> 25, (check & 0x1FFFFFF) << 5 ^ value
        for i, gen in enumerate((0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)):
            check ^= gen if top >> i & 1 else 0
    check ^= BECH32M
    values += [check >> 5 * (5 - i) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[v] for v in values)


def report(rows, names=None):
    """CSV text from rows of (day of December 2026, payee, zatoshi, memo, txid)."""
    lines = ["date,payee,address,amount_zec,memo,txid"]
    for day, who, zats, memo, tx in rows:
        name = (names or {}).get(who, f"Payee {who}")
        lines.append(f"2026-12-{day:02d},{name},{unified(who, extra=True)},{zec(zats)},{memo},{tx}")
    return "\n".join(lines) + "\n"


def txid(n):
    return bytes([n] * 32).hex()


def wallet(path, payments, funds=100_000, unreadable=(), incoming_only=False, birth=1, pools=("sapling", "orchard")):
    """payments: list of transactions, each (day number, [(payee, zats, memo), ...]).

    Payee "SELF" is the treasury itself: as in Zkool, it leaves a note and no output. Transactions listed in `unreadable` lose their outputs.
    """
    con = sqlite3.connect(path)
    con.execute("PRAGMA synchronous = OFF")
    con.executescript(SCHEMA)
    con.execute("INSERT INTO props VALUES ('coin', '1')")
    con.execute("INSERT INTO accounts VALUES (1, NULL, ?)", (birth,))
    for pool in pools:
        key = (None, b"k") if incoming_only else (b"k", None)
        con.execute(f"INSERT INTO {pool}_accounts VALUES (1, NULL, ?, ?)", key)
    con.execute("INSERT INTO sync_heights VALUES (1, 3, 999)")
    con.execute("INSERT INTO headers VALUES (1, 999, ?, 0)", (b"\x01" + b"\xab" * 31,))
    own = receiver("SELF")[:11]

    def tx(n, day, fee):
        con.execute("INSERT INTO transactions VALUES (?, ?, ?, 1, ?, ?)",
                    (n, bytes([n] * 32), 100 + n, DAY0 + (day - 1) * 86400 + 3600, fee))

    tx(1, 1, 777)  # incoming: its fee was paid by somebody else
    note = con.execute("INSERT INTO notes VALUES (NULL, 1, 1, 3, ?, ?, NULL)", (funds, own)).lastrowid
    left = funds
    for n, (day, outs) in enumerate(payments, 2):
        tx(n, day, FEE)
        con.execute("INSERT INTO spends VALUES (?, 1, ?, ?)", (note, n, -left))
        left -= sum(z for who, z, _ in outs if who != "SELF") + FEE
        kept = [z for who, z, _ in outs if who == "SELF"]
        change = left - sum(kept)
        for zats in kept:
            con.execute("INSERT INTO notes VALUES (NULL, 1, ?, 3, ?, ?, NULL)", (n, zats, own))
        note = con.execute("INSERT INTO notes VALUES (NULL, 1, ?, 3, ?, ?, NULL)", (n, change, own)).lastrowid
        left = change
        if n in unreadable:
            continue
        for vout, (who, zats, memo) in enumerate([*(o for o in outs if o[0] != "SELF"), ("SELF", change, "")]):
            out = con.execute("INSERT INTO outputs VALUES (NULL, 1, ?, ?, 3, ?, ?, ?)",
                              (100 + n, n, vout, zats, unified(who))).lastrowid
            con.execute("INSERT INTO memos VALUES (NULL, ?, ?)", (out, memo))
    con.commit()
    con.close()
    return path
