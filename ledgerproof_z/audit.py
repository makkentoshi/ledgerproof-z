"""Compare report rows with wallet outputs. Code decides every verdict; nothing is guessed."""

from dataclasses import dataclass

from .match import match, unclear_groups

PROVEN = "PROVEN"
CONTRADICTED = "CONTRADICTED"
NOT_FOUND = "NOT_FOUND"
UNDECLARED = "UNDECLARED"
UNEXPLAINED = "UNEXPLAINED"
AMBIGUOUS = "AMBIGUOUS"
VERDICTS = (UNDECLARED, CONTRADICTED, NOT_FOUND, UNEXPLAINED, AMBIGUOUS, PROVEN)
DATE_SLACK_DAYS = 1


@dataclass(frozen=True)
class Finding:
    verdict: str
    reason: str
    row: object = None
    outputs: tuple = ()
    zats: int = 0
    txid: str = ""


def zec(zats):
    sign, zats = ("-" if zats < 0 else ""), abs(zats)
    return f"{sign}{zats // 100_000_000}.{zats % 100_000_000:08d}"


def _same_payee(row, output):
    return bool(row.receivers & output.receivers)


def _exact(row, output):
    return (
        _same_payee(row, output)
        and row.zats == output.zats
        and (not row.memo or row.memo == output.memo)
        and (not row.txid or row.txid == output.txid)
    )


def _differences(row, output):
    found = []
    if row.zats != output.zats:
        found.append(f"report says {zec(row.zats)}, wallet sent {zec(output.zats)}")
    if not _same_payee(row, output):
        found.append("money went to a different address")
    if row.memo and row.memo != output.memo:
        found.append("memo is different")
    return "; ".join(found)


def _near(row, output):
    return abs((row.day - output.day).days) <= DATE_SLACK_DAYS


def audit(rows, wallet):
    """Return findings. Each output closes at most one row."""
    findings = []
    free = {o.id: o for o in wallet.outputs}
    pending = {row.line: row for row in rows}

    def close(row, verdict, reason, outputs=()):
        del pending[row.line]
        zats = outputs[0].zats if verdict in (PROVEN, CONTRADICTED) and outputs else row.zats
        txid = outputs[0].txid if len(outputs) == 1 else row.txid
        findings.append(Finding(verdict, reason, row, tuple(outputs), zats, txid))

    # 1. Pair rows with payments that fit exactly. Rows that name more details choose first.
    order = sorted(pending, key=lambda n: (not pending[n].txid, not pending[n].memo, n))
    fits = {n: [o.id for o in wallet.outputs if _exact(pending[n], o)] for n in order}
    close_by = {n: [i for i in fits[n] if _near(pending[n], free[i])] for n in order}
    pairs = match(order, fits, close_by)

    # 2. More equal payments than rows: which one a row means cannot be known.
    for lines, ids in unclear_groups(pairs, fits, close_by, [o.id for o in wallet.outputs]):
        options = [free.pop(i) for i in sorted(ids)]
        for line in lines:
            del pairs[line]
            close(pending[line], AMBIGUOUS, f"{len(options)} equal payments fit this row", options)
        extra = len(options) - len(lines)
        findings.append(Finding(UNDECLARED, f"equal payments missing from the report: {extra} of "
                                f"{len(options)}", None, tuple(options), extra * options[0].zats))

    # 3. Everything else that is paired is proven.
    for line, i in pairs.items():
        row, output = pending[line], free.pop(i)
        late = "" if _near(row, output) else f" (paid on {output.day}, report says {row.day})"
        close(row, PROVEN, f"address and amount match{late}", (output,))

    # 4. The payment can be identified, but the report describes it wrongly.
    for row in list(pending.values()):
        if any(value in wallet.own_ids or value[:11] in wallet.own_ids for _, value in row.receivers):
            close(row, CONTRADICTED, "the payee address belongs to the treasury's own wallet")
            continue
        if row.txid:
            same_tx = [o for o in free.values() if o.txid == row.txid]
            options = [o for o in same_tx if _same_payee(row, o)] or [o for o in same_tx if o.zats == row.zats]
        elif row.memo:
            options = [o for o in free.values() if o.memo == row.memo]
            options = options or [o for o in free.values() if _same_payee(row, o) and o.zats == row.zats]
        else:
            options = []
        if len(options) == 1:
            free.pop(options[0].id)
            close(row, CONTRADICTED, _differences(row, options[0]), options)

    gaps = list(wallet.gaps)
    for row in list(pending.values()):
        if any(g.txid == row.txid and g.zats == row.zats for g in gaps):
            close(row, UNEXPLAINED, "the amount left, but this key cannot read who received it")
        elif fits[row.line]:
            close(row, NOT_FOUND, "this payment is already used by another row: possible double claim")
        else:
            where = "the named transaction" if row.txid else "the wallet"
            close(row, NOT_FOUND, f"{where} has no such payment")

    for output in free.values():
        findings.append(Finding(UNDECLARED, "money left the wallet and the report does not mention it",
                                None, (output,), output.zats, output.txid))
    for gap in gaps:
        findings.append(Finding(UNEXPLAINED, "money left with no readable recipient, or as a fee far above the standard",
                                None, (), gap.zats, gap.txid))
    return sorted(findings, key=lambda f: (VERDICTS.index(f.verdict), f.row.line if f.row else 0))


def is_clean(findings, wallet):
    return wallet.unexplained == 0 and all(f.verdict == PROVEN for f in findings)
