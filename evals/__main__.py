"""Try to fool the audit. Needs only Python: no wallet, no network, no coins.

Part 1 runs named tricks and compares every verdict with the expected one.
Part 2 invents random treasuries, with honest reports and with one lie in each.
Both parts also search the public page for private values.
"""

import argparse
import random
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from ledgerproof_z.audit import UNDECLARED, is_clean, zec
from ledgerproof_z.check import check
from ledgerproof_z.page import full_page, public_page
from ledgerproof_z.public import make_anchors, public_facts

from .cases import CASES, LIMITS
from .synthetic import report, txid, wallet

LIES = ("hide a payment", "inflate an amount", "change the payee address", "claim a payment twice",
        "invent a payment", "cite another transaction")


def run(folder, case):
    """Return (verdicts or 'REFUSED', clean, leaks, pages)."""
    db, csv = Path(folder) / "wallet.db", Path(folder) / "report.csv"
    db.unlink(missing_ok=True)
    wallet(db, case["payments"], **case.get("wallet", {}))
    csv.write_bytes(case["report"].encode("utf-8"))
    try:
        findings, facts = check(db, csv)
    except ValueError:
        return "REFUSED", False, [], None, []
    anchors = make_anchors(facts, csv.read_bytes())
    public = public_page(public_facts(findings, facts, anchors))
    private = {anchors.salt}
    for output in facts.outputs:
        private |= {output.address[:24], output.txid[:16], output.memo}
    private |= {f.row.payee for f in findings if f.row}
    leaks = [p for p in private if len(p) > 3 and p in public]
    return Counter(f.verdict for f in findings), is_clean(findings, facts), leaks, (
        full_page(findings, facts, anchors), public), findings


def named(folder, out):
    failed = leaked = 0
    for case in CASES:
        got, _, leaks, pages, _ = run(folder, case)
        want = case["expect"] if case["expect"] == "REFUSED" else Counter(case["expect"])
        ok = got == want
        failed += not ok
        leaked += bool(leaks)
        shown = got if got == "REFUSED" else ", ".join(f"{k} {v}" for k, v in sorted(got.items()))
        print(f"{'ok  ' if ok else 'FAIL'}  {case['name']:<52} {shown}")
        if not ok:
            print(f"      expected {want}")
        if out and pages:
            target = out / case["name"].replace(" ", "-").replace(",", "")
            target.mkdir(parents=True, exist_ok=True)
            for name, page in zip(("full", "public"), pages):
                (target / f"{name}.html").write_text(page, encoding="utf-8", newline="\n")
    return failed, leaked


def treasury(rng):
    """Random payments. Few payees and few amounts, so equal payments are common."""
    payments = [(rng.randint(1, 28), [(f"payee{rng.randint(1, 4)}", rng.choice((500, 700, 900)),
                                       rng.choice(("", "", "Rent", "Work"))) for _ in range(rng.randint(1, 3))])
                for _ in range(rng.randint(1, 8))]
    payments.sort(key=lambda p: p[0])
    rows = [[day, who, zats, memo if rng.random() < .6 else "", txid(n) if rng.random() < .3 else ""]
            for n, (day, outs) in enumerate(payments, 2) for who, zats, memo in outs]
    rng.shuffle(rows)
    return payments, rows


def lie(rng, kind, rows, payments):
    """Change the rows in place. Return the hidden amount when a payment was removed."""
    row = rng.choice(rows)
    if kind == "hide a payment":
        rows.remove(row)
        return row[2]
    if kind == "inflate an amount":
        row[2] += rng.choice((1, 200, 5000))
    elif kind == "change the payee address":
        row[1] = "friend"
    elif kind == "claim a payment twice":
        rows.append(list(row))
    elif kind == "invent a payment":
        rows.append([rng.randint(1, 28), "ghost", 500, "", ""])
    else:
        row[4] = txid(200)
    return None


def randomized(folder, count, seed):
    rng = random.Random(seed)
    false_alarms = leaked = 0
    missed, tried = Counter(), Counter()
    for i in range(count):
        kind = None if i % 2 == 0 else LIES[i // 2 % len(LIES)]
        payments, rows = treasury(rng)
        hidden = lie(rng, kind, rows, payments) if kind else None
        _, clean, leaks, _, findings = run(folder, {"payments": payments, "report": report(rows)})
        leaked += bool(leaks)
        if kind is None:
            if not clean:
                false_alarms += 1
                if false_alarms <= 3:
                    print(f"      false alarm in treasury {i}: {[(f.verdict, f.reason) for f in findings if f.verdict != 'PROVEN']}")
            continue
        tried[kind] += 1
        found = sum(f.zats for f in findings if f.verdict == UNDECLARED)
        if clean or (hidden is not None and found != hidden):
            missed[kind] += 1
            if sum(missed.values()) <= 3:
                print(f"      missed in treasury {i} ({kind}): clean={clean} found {zec(found)}")
    for kind in LIES:
        print(f"{'FAIL' if missed[kind] else 'ok  '}  {kind:<52} caught {tried[kind] - missed[kind]} of {tried[kind]}")
    honest = (count + 1) // 2
    print(f"{'FAIL' if false_alarms else 'ok  '}  {'honest reports':<52} passed {honest - false_alarms} of {honest}")
    return false_alarms + sum(missed.values()), leaked


def main(argv=None):
    parser = argparse.ArgumentParser(prog="evals", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--random", type=int, default=600, metavar="N", help="random treasuries (default 600)")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path, metavar="DIR", help="also write both HTML pages of every named case")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        print(f"Named cases ({len(CASES)})\n")
        failed, leaked = named(folder, args.out)
        print(f"\nRandom treasuries ({args.random}, seed {args.seed})\n")
        more, more_leaks = randomized(folder, args.random, args.seed)
    print("\nWhat this audit cannot catch\n")
    for limit in LIMITS:
        print(f"  -   {limit}")
    leaked += more_leaks
    print(f"\nPublic pages with a private value: {leaked}")
    print(f"RESULT: {'PASS' if not failed + more + leaked else 'FAIL'} in {time.perf_counter() - started:.1f} s")
    return int(bool(failed + more + leaked))


if __name__ == "__main__":
    sys.exit(main())
