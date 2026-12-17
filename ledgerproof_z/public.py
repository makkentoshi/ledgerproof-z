"""Choose what the public may see. The public page is built from these facts and nothing else."""

import hashlib
import secrets
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .audit import UNDECLARED, VERDICTS, is_clean

MIN_PAYMENTS = 3  # with fewer payments, totals would reveal single amounts


@dataclass(frozen=True)
class Anchors:
    """Values that tie a page to one wallet key, one report file, one block and one engine."""

    wallet: str
    report: str
    salt: str  # private: only the full report shows it
    block: int
    block_hash: str
    engine: str


@dataclass(frozen=True)
class PublicFacts:
    matches: bool
    adds_up: bool
    counts: dict
    network: str
    pools: tuple
    period: str
    blocks: tuple
    balance: dict | None
    undeclared: int | None
    wallet_id: str
    report_id: str
    block_hash: str
    engine: str


def engine_id():
    """Hash of the engine's own source, the same on every system."""
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()[:16]


def make_anchors(wallet, report_bytes):
    # A plain hash of the report would let anyone test guesses about its content. Salt stops that.
    salt = secrets.token_bytes(16)
    return Anchors(
        wallet=wallet.key_id,
        report=hashlib.sha256(salt + report_bytes).hexdigest(),
        salt=salt.hex(),
        block=wallet.synced_to,
        block_hash=wallet.block_hash,
        engine=engine_id(),
    )


def public_facts(findings, wallet, anchors, start=None, end=None, show_undeclared=False):
    enough = len(wallet.outputs) + len(wallet.gaps) >= MIN_PAYMENTS
    balance = {k: getattr(wallet, k) for k in ("opening", "received", "sent", "fees", "closing", "unexplained")}
    return PublicFacts(
        matches=is_clean(findings, wallet),
        adds_up=wallet.unexplained == 0,
        counts={v: Counter(f.verdict for f in findings)[v] for v in VERDICTS},
        network=wallet.network,
        pools=wallet.pools,
        period=_period(wallet, start, end),
        blocks=(wallet.scanned_from, wallet.synced_to),
        balance=balance if enough else None,
        undeclared=sum(f.zats for f in findings if f.verdict == UNDECLARED) if show_undeclared else None,
        wallet_id=anchors.wallet,
        report_id=anchors.report,
        block_hash=anchors.block_hash,
        engine=anchors.engine,
    )


def _period(wallet, start, end):
    """Days the auditor chose are public. Days of real payments are not, so only their month is shown."""
    if not wallet.first_day or not wallet.last_day:
        return "no activity"
    first = start.isoformat() if start else f"{wallet.first_day:%B %Y}"
    last = end.isoformat() if end else f"{wallet.last_day:%B %Y}"
    return first if first == last else f"{first} to {last}"
