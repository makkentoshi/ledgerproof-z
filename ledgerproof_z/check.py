"""One audit from start to end: open the wallet, read the report, compare."""

from contextlib import closing

from .audit import audit
from .report import read
from .wallet import load, network
from .zkool import connect, secret_fields


def check(wallet_path, report_path, start=None, end=None):
    """Return (findings, wallet). Raise ValueError when the input cannot be audited."""
    with closing(connect(wallet_path)) as con:
        if found := secret_fields(con):
            raise ValueError(f"this wallet can spend ({', '.join(found)}): use a view-only wallet")
        rows = read(report_path, network(con))
        wallet = load(con, start, end)
    return audit(rows, wallet), wallet
