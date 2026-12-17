"""Check a spending report against a view-only Zcash wallet."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from .audit import VERDICTS, is_clean, zec
from .check import check
from .page import full_page, public_page
from .public import make_anchors, public_facts


def safe(text):
    """Memos and names come from other people: no control characters in the terminal."""
    return "".join(c if c.isprintable() else "?" for c in text)


def text_report(findings, wallet):
    hidden = [p for p in ("transparent", "sapling", "orchard") if p not in wallet.pools]
    lines = [f"Wallet: {wallet.network}net, blocks {wallet.scanned_from} to {wallet.synced_to}, "
             f"{wallet.first_day} to {wallet.last_day} (UTC)",
             f"Key reads: {', '.join(wallet.pools)}" + (f"  NOT VISIBLE: {', '.join(hidden)}" if hidden else ""),
             ""]
    for f in findings:
        name = f"line {f.row.line} {f.row.payee}" if f.row else "not in report"
        lines.append(f"{f.verdict:<13}{zec(f.zats):>14}  {safe(name)}")
        lines.append(f"{'':<29}{safe(f.reason)}")
        for o in f.outputs:
            memo = f" memo: {safe(o.memo)}" if o.memo else ""
            lines.append(f"{'':<29}tx {o.txid[:16]}... block {o.height}{memo}")
        if f.txid and not f.outputs:
            lines.append(f"{'':<29}tx {f.txid[:16]}...")
    counts = Counter(f.verdict for f in findings)
    lines += ["", "  ".join(f"{v} {counts[v]}" for v in VERDICTS),
              f"Own transfers and change, not counted as spending: {len(wallet.internal)}",
              f"Balance: {zec(wallet.opening)} + {zec(wallet.received)} - {zec(wallet.sent)} - "
              f"{zec(wallet.fees)} fees = {zec(wallet.closing)}"
              + ("" if wallet.unexplained == 0 else f"  DOES NOT ADD UP by {zec(wallet.unexplained)}"),
              "", "RESULT: the report matches this wallet" if is_clean(findings, wallet)
              else "RESULT: the report does NOT match this wallet",
              "Scope: this wallet, these blocks and this period. Other wallets are not visible."]
    return "\n".join(lines)


def json_report(findings, wallet):
    return json.dumps({
        "matches": is_clean(findings, wallet),
        "network": wallet.network,
        "blocks": [wallet.scanned_from, wallet.synced_to],
        "pools": wallet.pools,
        "balance": {k: getattr(wallet, k) for k in
                    ("opening", "received", "sent", "fees", "closing", "unexplained")},
        "findings": [{
            "verdict": f.verdict, "reason": f.reason, "zats": f.zats,
            "line": f.row.line if f.row else None,
            "payments": [{"txid": o.txid, "height": o.height, "zats": o.zats, "memo": o.memo}
                         for o in f.outputs],
        } for f in findings],
    }, indent=2, ensure_ascii=False)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ledgerproof_z", description=__doc__)
    parser.add_argument("wallet", help="Zkool database made from a viewing key")
    parser.add_argument("report", help="CSV: date,payee,address,amount_zec[,memo][,txid]")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--to", dest="end", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--json", action="store_true", help="print JSON (contains private details)")
    parser.add_argument("--out", type=Path, metavar="DIR", help="write full.html (private) and public.html")
    parser.add_argument("--show-undeclared", action="store_true",
                        help="print the undeclared total on the public page")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        findings, wallet = check(args.wallet, args.report, args.start, args.end)
    except sqlite3.Error as exc:
        print(f"ERROR\nthis is not a supported Zkool database: {safe(str(exc))}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"ERROR\n{safe_lines(exc)}", file=sys.stderr)
        return 2
    if args.out:
        anchors = make_anchors(wallet, Path(args.report).read_bytes())
        facts = public_facts(findings, wallet, anchors, args.start, args.end, args.show_undeclared)
        args.out.mkdir(parents=True, exist_ok=True)
        for name, page in (("full", full_page(findings, wallet, anchors)), ("public", public_page(facts))):
            (args.out / f"{name}.html").write_text(page, encoding="utf-8", newline="\n")
    print((json_report if args.json else text_report)(findings, wallet))
    return 0 if is_clean(findings, wallet) else 1


def safe_lines(exc):
    return "\n".join(safe(line) for line in str(exc).splitlines())


if __name__ == "__main__":
    sys.exit(main())
