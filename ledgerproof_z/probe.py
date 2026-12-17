"""Go/no-go test: does a view-only wallet see the same outgoing payments as the real one?

Usage: python -m ledgerproof_z.probe WALLET.db WATCH.db
"""

import sys

from .zkool import connect, outgoing, secret_fields, spending_txids


def compare(wallet, watch):
    """Return (passed, lines)."""
    sent, seen = outgoing(wallet), outgoing(watch)
    missing = [p for p in sent if p not in seen]
    extra = [p for p in seen if p not in sent]
    unseen_spends = spending_txids(wallet) - spending_txids(watch)
    secrets = secret_fields(watch)
    checks = [
        ("wallet has at least one outgoing payment", bool(sent)),
        ("view-only database holds no seed or spending key", not secrets),
        ("every spending transaction is visible", not unseen_spends),
        ("recipient, amount and memo match for every payment", not missing and not extra),
    ]
    lines = [f"{'PASS' if ok else 'FAIL'}  {name}" for name, ok in checks]
    lines += [f"      secret present: {name}" for name in secrets]
    lines += [f"      not seen: {p.txid} {p.zats} zats memo={p.memo!r}" for p in missing]
    lines += [f"      only in view-only: {p.txid} {p.zats} zats memo={p.memo!r}" for p in extra]
    return all(ok for _, ok in checks), lines


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__)
        return 2
    try:
        wallet, watch = connect(args[0]), connect(args[1])
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR {exc}")
        return 2
    passed, lines = compare(wallet, watch)
    print("\n".join(lines))
    print("GO" if passed else "NO-GO")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
