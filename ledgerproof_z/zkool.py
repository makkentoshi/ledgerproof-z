"""Read payments from a Zkool wallet database, read-only.

The seed and spending keys are never selected. We only ask SQLite whether they are present.
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

SECRET_COLUMNS = {"seed", "xsk", "sk"}


@dataclass(frozen=True)
class Payment:
    txid: str
    height: int
    address: str
    zats: int
    memo: str


def connect(path):
    db = Path(path).resolve()
    if not db.is_file():
        raise FileNotFoundError(f"No wallet database at {db}")
    con = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
    try:
        con.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.DatabaseError as exc:
        con.close()
        raise ValueError(f"{db.name} is not readable: it has a password or is not a wallet file") from exc
    return con


def secret_fields(con):
    """Names of secret columns that hold a value, such as 'accounts.seed'."""
    found = []
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    for table in tables:
        columns = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]
        for column in columns:
            if column.lower() not in SECRET_COLUMNS:
                continue
            used = con.execute(
                f'SELECT count(*) FROM "{table}" WHERE "{column}" IS NOT NULL AND length("{column}") > 0'
            ).fetchone()[0]
            if used:
                found.append(f"{table}.{column}")
    return sorted(found)


def outgoing(con):
    """Outputs this wallet sent, with the recipient it could decrypt."""
    rows = con.execute(
        """SELECT t.txid, t.height, o.address, o.value, coalesce(m.memo_text, '')
           FROM outputs o
           JOIN transactions t ON t.id_tx = o.tx
           LEFT JOIN memos m ON m.output = o.id_output
           ORDER BY t.height, t.id_tx, o.pool, o.vout"""
    )
    return [Payment(bytes(txid)[::-1].hex(), *rest) for txid, *rest in rows]


def spending_txids(con):
    """Transactions that spent this wallet's notes, even if no recipient was decrypted."""
    rows = con.execute("SELECT DISTINCT t.txid FROM spends s JOIN transactions t ON t.id_tx = s.tx")
    return {bytes(r[0])[::-1].hex() for r in rows}
