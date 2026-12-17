"""Read the treasurer's spending report (CSV). Any unreadable row stops the audit."""

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from . import address

REQUIRED = ("date", "payee", "address", "amount_zec")
OPTIONAL = ("memo", "txid")
ZATS = 100_000_000
MAX_ZATS = 21_000_000 * ZATS


class ReportError(ValueError):
    """Every problem found in the report, one per line."""


@dataclass(frozen=True)
class Row:
    line: int
    day: date
    payee: str
    address: str
    receivers: frozenset
    zats: int
    memo: str
    txid: str


def parse_amount(text):
    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,8})?", text):
        raise ValueError(f"amount {text!r} must look like 1.25 (a dot, at most 8 decimals, no minus)")
    zats = int(Decimal(text) * ZATS)
    if not 0 < zats <= MAX_ZATS:
        raise ValueError(f"amount {text!r} is out of range")
    return zats


def _row(line, cells, network):
    try:
        day = date.fromisoformat(cells["date"])
    except ValueError:
        raise ValueError(f"date {cells['date']!r} must look like 2026-12-31") from None
    found, receivers = address.decode(cells["address"])
    if found != network:
        raise ValueError(f"address is for {found}net, the wallet is on {network}net")
    txid = cells["txid"].lower()
    if txid and not re.fullmatch(r"[0-9a-f]{64}", txid):
        raise ValueError("txid must be 64 hex characters")
    amount = parse_amount(cells["amount_zec"])
    return Row(line, day, cells["payee"], cells["address"], receivers, amount, cells["memo"], txid)


def read(path, network):
    rows, problems = [], []
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, strict=True)
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                raise ReportError(f"the report has no column: {', '.join(missing)}")
            for raw in reader:
                line = reader.line_num
                if None in raw or None in raw.values():
                    problems.append(f"line {line}: wrong number of columns (a comma inside a number?)")
                    continue
                cells = {c: (raw.get(c) or "").strip() for c in REQUIRED + OPTIONAL}
                try:
                    rows.append(_row(line, cells, network))
                except ValueError as exc:
                    problems.append(f"line {line}: {exc}")
    except UnicodeDecodeError:
        raise ReportError("the report is not UTF-8 text") from None
    except csv.Error as exc:
        raise ReportError(f"the report is not valid CSV: {exc}") from None
    if problems:
        raise ReportError("\n".join(problems))
    return rows
