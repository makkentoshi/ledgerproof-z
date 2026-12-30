"""Turn a Zkool database into the facts an audit needs: who was paid, and does the money add up."""

import hashlib
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone

from . import address

NETWORKS = {"0": "main", "1": "test"}
FEE_PER_ACTION = 5000  # ZIP 317, the standard fee rule. The smallest transaction counts as two actions.


@dataclass(frozen=True)
class Output:
    id: int
    txid: str
    height: int
    day: date
    address: str
    receivers: frozenset
    zats: int
    memo: str
    own: bool


@dataclass(frozen=True)
class Gap:
    """Money that left in a transaction and that no readable output or normal fee explains."""

    txid: str
    height: int
    day: date
    zats: int


@dataclass(frozen=True)
class Wallet:
    network: str
    scanned_from: int
    synced_to: int
    pools: tuple
    first_day: date | None
    last_day: date | None
    outputs: tuple
    internal: tuple
    gaps: tuple
    own_ids: frozenset
    opening: int
    received: int
    sent: int
    fees: int
    closing: int
    key_id: str
    block_hash: str

    @property
    def unexplained(self):
        """opening + received - sent - fees - closing. Zero means the balance adds up."""
        return self.opening + self.received - self.sent - self.fees - self.closing


def network(con):
    row = con.execute("SELECT value FROM props WHERE key = 'coin'").fetchone()
    if not row or str(row[0]) not in NETWORKS:
        raise ValueError("the wallet is on an unsupported network")
    return NETWORKS[str(row[0])]


def _account(con):
    ids = [r[0] for r in con.execute("SELECT id_account FROM accounts")]
    if len(ids) != 1:
        raise ValueError(f"the database must hold exactly one account, found {len(ids)}")
    return ids[0]


def _visible_pools(con, account):
    """Pools this key can read in full. An incoming-only key hides spending, so it is refused."""
    pools = []
    for pool in ("transparent", "sapling", "orchard"):
        row = con.execute(
            f"SELECT xvk IS NOT NULL, ivk IS NOT NULL FROM {pool}_accounts WHERE account = ?", (account,)
        ).fetchone()
        if row and row[0]:
            pools.append(pool)
        elif row and row[1]:
            raise ValueError("this is an incoming-only key, it hides every payment out: "
                             "ask for the unified FULL viewing key")
    if not pools:
        raise ValueError("the wallet has no full viewing key")
    return tuple(pools)


def _key_id(con, account):
    """Short hash of the viewing keys. It names the wallet and cannot be turned back into a key."""
    digest = hashlib.sha256(b"LedgerProof Z wallet key")
    for pool in ("transparent", "sapling", "orchard"):
        row = con.execute(f"SELECT xvk FROM {pool}_accounts WHERE account = ?", (account,)).fetchone()
        key = bytes(row[0]) if row and row[0] else b""
        digest.update(len(key).to_bytes(4, "big") + key)
    return digest.hexdigest()[:16]


def load(con, start=None, end=None):
    """Read one account. `start` and `end` are UTC days, both included."""
    account = _account(con)
    pools = _visible_pools(con, account)
    birth = con.execute("SELECT birth FROM accounts").fetchone()[0]
    heights = [r[0] for r in con.execute("SELECT height FROM sync_heights WHERE account = ?", (account,))]
    if not heights:
        raise ValueError("the wallet has never been synchronized")

    txs = {}
    for id_tx, txid, height, time, fee in con.execute(
        "SELECT id_tx, txid, height, time, fee FROM transactions WHERE account = ?", (account,)
    ):
        if time is None:
            raise ValueError(f"block time is missing at height {height}: synchronize the wallet again")
        txs[id_tx] = (bytes(txid)[::-1].hex(), height, datetime.fromtimestamp(time, timezone.utc).date(), fee)

    notes, received, spent = Counter(), Counter(), Counter()
    for tx, pool, value, diversifier in con.execute(
        "SELECT tx, pool, value, diversifier FROM notes WHERE account = ? AND id_asset IS NULL", (account,)
    ):
        received[tx] += value
        if diversifier:
            notes[tx, pool, value, bytes(diversifier)] += 1
    # A spend must use up one of this wallet's notes, for exactly the note's value.
    # Otherwise somebody edited the file to make money disappear.
    broken = con.execute(
        """SELECT count(*) FROM spends s LEFT JOIN notes n ON n.id_note = s.id_note
           WHERE s.account = ? AND (n.id_note IS NULL OR s.value != -n.value)""", (account,)
    ).fetchone()[0]
    if broken:
        raise ValueError(f"the wallet database does not add up ({broken} spends do not match a note): "
                         "make the view-only wallet yourself from the viewing key")
    for tx, value in con.execute(
        """SELECT s.tx, s.value FROM spends s JOIN notes n ON n.id_note = s.id_note
           WHERE s.account = ? AND n.id_asset IS NULL""", (account,)
    ):
        spent[tx] += abs(value)
    if not set(received) | set(spent) <= set(txs):
        raise ValueError("the wallet database is incomplete: synchronize it again")
    own_transparent = {r[0] for r in con.execute(
        "SELECT address FROM transparent_address_accounts WHERE account = ?", (account,))}

    tip = con.execute("SELECT hash FROM headers WHERE account = ? AND height = ?", (account, min(heights))).fetchone()

    def inside(tx):
        day = txs[tx][2]
        return (start is None or day >= start) and (end is None or day <= end)

    readable, internal, out_by_tx = [], [], Counter()
    for id_output, tx, pool, value, text, memo in con.execute(
        """SELECT o.id_output, o.tx, o.pool, o.value, o.address, coalesce(m.memo_text, '')
           FROM outputs o LEFT JOIN memos m ON m.output = o.id_output
           WHERE o.account = ? ORDER BY o.height, o.tx, o.pool, o.vout""", (account,)
    ):
        if tx not in spent:
            continue
        _, receivers = address.decode(text)
        key = next((k for k in ((tx, pool, value, r[1][:11]) for r in receivers) if notes[k] > 0), None)
        own = key is not None or text in own_transparent
        if key:
            notes[key] -= 1
        if not own:
            out_by_tx[tx] += value
        if inside(tx):
            txid, height, day, _ = txs[tx]
            item = Output(id_output, txid, height, day, text, receivers, value, memo.strip(), own)
            (internal if own else readable).append(item)

    # Anything above the standard fee is not accepted as a fee: a payment could be hidden there.
    # Counting every spend, output and note gives a limit no lower than the rule, so honest fees pass.
    actions = Counter()
    for table in ("spends", "outputs", "notes"):
        actions.update(dict(con.execute(
            f"SELECT tx, count(*) FROM {table} WHERE account = ? GROUP BY tx", (account,))))
    fees = {tx: min(txs[tx][3], FEE_PER_ACTION * max(2, actions[tx])) for tx in spent}

    gaps = []
    for tx in spent:
        txid, height, day, _ = txs[tx]
        gap = spent[tx] - received[tx] - out_by_tx[tx] - fees[tx]
        if gap and inside(tx):
            gaps.append(Gap(txid, height, day, gap))

    period = [tx for tx in txs if inside(tx)]
    before = [tx for tx in txs if start is not None and txs[tx][2] < start]
    until = [tx for tx in txs if end is None or txs[tx][2] <= end]
    days = [txs[tx][2] for tx in period]
    # The first 11 bytes of a shielded receiver are its diversifier. Zkool keeps it for our own notes.
    own_ids = {d for _, _, _, d in notes}
    own_ids |= {value for a in own_transparent for _, value in address.decode(a)[1]}
    return Wallet(
        network=network(con),
        scanned_from=birth,
        synced_to=min(heights),
        pools=pools,
        first_day=start or min(days, default=None),
        last_day=end or max(days, default=None),
        outputs=tuple(readable),
        internal=tuple(internal),
        gaps=tuple(sorted(gaps, key=lambda g: (g.height, g.txid))),
        own_ids=frozenset(own_ids),
        opening=sum(received[tx] - spent[tx] for tx in before),
        received=sum(received[tx] for tx in period if tx not in spent),
        sent=sum(out_by_tx[tx] for tx in period),
        fees=sum(fees[tx] for tx in period if tx in spent),
        closing=sum(received[tx] - spent[tx] for tx in until),
        key_id=_key_id(con, account),
        block_hash=bytes(tip[0])[::-1].hex() if tip else "not stored in the wallet",
    )
