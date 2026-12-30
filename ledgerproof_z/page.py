"""Two static HTML pages: the full report for the auditor and the public report.

No scripts and no outside requests. Every value from a CSV or a memo is escaped.
"""

from collections import Counter
from html import escape

from .audit import (AMBIGUOUS, CONTRADICTED, DATE_SLACK_DAYS, NOT_FOUND, PROVEN, UNDECLARED, UNEXPLAINED, VERDICTS, is_clean, zec)

LABELS = {
    UNDECLARED: ("Undeclared", "Money left the wallet. The report does not mention it."),
    CONTRADICTED: ("Contradicted", "The payment exists, but the report describes it wrongly."),
    NOT_FOUND: ("Not found", "The report lists a payment the wallet did not make."),
    UNEXPLAINED: ("Unexplained", "Money left with no readable recipient, or as a fee far above the standard."),
    AMBIGUOUS: ("Ambiguous", "Several equal payments fit. The program does not guess."),
    PROVEN: ("Proven", "The report and the wallet agree."),
}
TONE = {PROVEN: "ok", AMBIGUOUS: "warn", UNEXPLAINED: "warn"}

CSS = """
:root{color-scheme:dark;--void:#05060B;--ink:#F1F3F9;--mut:#A3ADBF;--line:#262C3B;--soft:#171B27;--card:#0D1019;
--gold:#F4B728;--sent:#8DB4FF;--left:#48526A;--ok:#4ADE9C;--okb:#0F2E22;--bad:#FF6B78;--badb:#3A1219;--warn:#FFC861;--warnb:#35270B}
*{box-sizing:border-box;min-width:0}
body{margin:0;background-color:var(--void);background-size:430px 390px,610px 530px;
background-image:radial-gradient(1px 1px at 12% 18%,#fff9,#0000),radial-gradient(1px 1px at 71% 62%,#fff7,#0000);color:var(--ink);font:16px/1.55 Inter,"Segoe UI",system-ui,sans-serif}
header,main,footer{padding-inline:max(16px,calc(50vw - 520px))}
header{position:relative;overflow:hidden;padding-block:20px 40px}header>*{position:relative}
.hole{position:absolute;top:56px;right:max(-40px,calc(50vw - 600px));width:400px;height:400px;--glow:var(--gold);
background:radial-gradient(circle,#000 0 31%,#FFF3DC 32.5%,var(--glow) 34.5%,#0000 68%);opacity:.9}
.hole::after{content:"";position:absolute;left:-16%;top:46%;width:132%;height:8%;border-radius:50%;transform:rotate(-12deg);
background:radial-gradient(closest-side,#FFF3DC,var(--glow) 45%,#0000)}.hole.bad{--glow:#FF3B4E}.hole.ok{--glow:#34C98A}
.bar{display:flex;flex-wrap:wrap;gap:8px 16px;justify-content:space-between;align-items:center;background:#0D1019E6;border:1px solid var(--line);
border-radius:24px;padding:10px 20px;font-size:14px}.bar b{font-size:17px;letter-spacing:-.02em}
h1{font-size:clamp(34px,6vw,60px);line-height:1.04;letter-spacing:-.04em;font-weight:600;max-width:23ch;
margin:52px 0 14px;text-wrap:balance}
.lead{font-size:18px;max-width:60ch;margin:0 0 30px}
.card{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:22px;padding:22px;
box-shadow:0 24px 60px -30px #000}
h2{font-size:26px;letter-spacing:-.03em;line-height:1.15;margin:44px 0 14px}
.tiles{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:18px}
.tiles i{flex:1 1 26px;height:44px;border-radius:9px;background:var(--bad)}
.tiles i.ok{background:var(--ok)}.tiles i.warn{background:var(--warn)}
.counts{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:14px;margin:0}
.counts dt{font-size:14px;color:var(--mut)}.counts dd{margin:0;font-size:32px;font-weight:600;line-height:1.15}
.counts .zero{color:#77829A}.tag{display:inline-block;border-radius:999px;padding:3px 11px;font-size:14px;
font-weight:600;background:var(--badb);color:var(--bad)}
.tag.ok{background:var(--okb);color:var(--ok)}.tag.warn{background:var(--warnb);color:var(--warn)}
.find{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 20px;margin-bottom:12px;box-shadow:none}
.find h3{margin:8px 0 0;font-size:19px;overflow-wrap:anywhere}.find p{margin:0;color:var(--mut)}
.sum{font-size:24px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
code{font:14px/1.5 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
.pay{grid-column:1/-1;border-top:1px solid var(--line);padding-top:8px;margin-top:8px;font-size:15px}
.flow{display:flex;height:34px;border-radius:9px;overflow:hidden;gap:2px}
.flow i{min-width:4px}.s0{background:var(--sent)}.s1{background:var(--bad)}.s2{background:var(--gold)}.s3{background:var(--left)}
.key{width:11px;height:11px;border-radius:3px;display:inline-block;margin-right:8px}
table{width:100%;border-collapse:collapse;margin-top:12px}td,th{text-align:left;padding:9px 8px;vertical-align:top;
border-top:1px solid var(--line)}th{font-size:14px;color:var(--mut);font-weight:500;border:0}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.wide{overflow-x:auto}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}.two h3{margin:0 0 8px;font-size:18px}
ul{margin:0;padding-left:19px}li{margin:5px 0}
.ids{display:grid;grid-template-columns:150px minmax(0,1fr);gap:8px 16px;margin:0}.ids dt{color:var(--mut)}.ids dd{margin:0}
footer{color:var(--mut);font-size:14px;padding-block:28px 48px}
@media(max-width:560px){.ids{grid-template-columns:1fr;gap:0}.ids dd{margin-bottom:10px}.find{grid-template-columns:1fr}
h1{margin-top:34px}.hole{right:-190px;top:20px;opacity:.5}}
@media print{:root{color-scheme:light;--void:#fff;--ink:#0B0F14;--mut:#566072;--line:#D5DBE5;--soft:#F3F6FA;--card:#fff;--ok:#15803D;
--okb:#DCFCE7;--bad:#C81E1E;--badb:#FEE2E2;--warn:#9A4A06;--warnb:#FEF3C7}body{background-image:none}.hole{display:none}.bar{background:none}
.tiles i,.flow i,.key{print-color-adjust:exact}.card{box-shadow:none;break-inside:avoid}}
"""


def clean(text):
    """Escape for HTML and drop control and text-direction characters."""
    return escape("".join(c if c.isprintable() else " " for c in str(text)), quote=True)


def unit(network):
    return "ZEC" if network == "main" else "TAZ"


def amount(zats, network):
    text = zec(zats).rstrip("0")
    return f"{text}00 {unit(network)}" if text.endswith(".") else f"{text} {unit(network)}"


def _tag(verdict):
    return f'<span class="tag {TONE.get(verdict, "bad")}">{LABELS[verdict][0]}</span>'


def _page(tone, title, badge, headline, lead, top, body, network, foot):
    net = "Zcash testnet: coins have no value" if network == "test" else "Zcash mainnet"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="referrer" content="no-referrer"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}</style></head><body>
<header><div class="hole {tone}" aria-hidden="true"></div><div class="bar"><b>LedgerProof Z</b><span>{badge} &middot; {net}</span></div>
<h1>{headline}</h1><p class="lead">{lead}</p>{top}</header>
<main>{body}</main><footer>{foot}</footer></body></html>
"""


def _summary(counts):
    tiles = "".join(f'<i class="{TONE.get(v, "bad")}"></i>' * counts[v] for v in VERDICTS)
    items = "".join(f'<div><dt>{LABELS[v][0]}</dt><dd class="{"" if counts[v] else "zero"}">{counts[v]}</dd></div>'
                    for v in VERDICTS)
    return f'<div class="card"><div class="tiles" aria-hidden="true">{tiles}</div><dl class="counts">{items}</dl></div>'


def _balance(b, network, undeclared):
    """Show where the money went. `undeclared` is None when the page must not tell its amount."""
    hidden = undeclared or 0
    sent = "Sent" if undeclared is None else "Sent and in the report"
    parts = [("s0", sent, b["sent"] - hidden), ("s1", "Sent, not in the report", hidden),
             ("s1", "Unexplained", b["unexplained"]), ("s2", "Network fees", b["fees"]),
             ("s3", "Left in the wallet", b["closing"])]
    parts = [p for p in parts if p[2]]
    total = sum(max(z, 0) for _, _, z in parts)
    flow = "".join(f'<i class="{c}" style="flex:{z / total:.5f}"></i>' for c, _, z in parts if z > 0)
    rows = "".join(f'<tr><td><span class="key {c}"></span>{name}</td><td class="n">{amount(z, network)}</td></tr>'
                   for c, name, z in parts)
    note = ("The balance adds up to the last zatoshi." if b["unexplained"] == 0
            else "The balance does not add up, so this report cannot be clean.")
    return f"""<div class="card"><div class="flow" aria-hidden="true">{flow}</div><table>
<tr><td>At the start</td><td class="n">{amount(b["opening"], network)}</td></tr>
<tr><td>Received</td><td class="n">{amount(b["received"], network)}</td></tr>{rows}</table><p>{note}</p></div>"""


def _limits(pools, public):
    unseen = [p for p in ("transparent", "sapling", "orchard") if p not in pools]
    missing = f"<li>Payments from pools this key cannot read: {', '.join(unseen)}.</li>" if unseen else ""
    statement = "<li>This page is the auditor's statement. It is not a zero-knowledge proof.</li>" if public else ""
    return f"""<h2>What this check can and cannot say</h2><div class="two">
<div class="card"><h3>It shows</h3><ul><li>Whether each report row matches a payment in the wallet.</li>
<li>Whether the wallet made payments that the report leaves out.</li><li>Whether the balance adds up.</li></ul></div>
<div class="card"><h3>It does not show</h3><ul><li>Other wallets, or blocks outside the checked range.</li>{missing}
<li>Who is behind an address: payee names are the treasurer's words.</li>
<li>Whether the goods or services were real.</li>{statement}</ul></div></div>"""


def _ids(pairs):
    return '<div class="card"><dl class="ids">' + "".join(
        f"<dt>{k}</dt><dd><code>{clean(v)}</code></dd>" for k, v in pairs) + "</dl></div>"


def _headline(findings, wallet):
    total = {v: sum(f.zats for f in findings if f.verdict == v and (v != UNEXPLAINED or not f.row)) for v in VERDICTS}
    money = lambda v: amount(total[v], wallet.network)
    number = Counter(f.verdict for f in findings)
    if number[UNDECLARED]:
        return f"{money(UNDECLARED)} left the wallet. The report is silent."
    if number[CONTRADICTED]:
        return "The report describes a real payment wrongly."
    if number[NOT_FOUND]:
        return f"{money(NOT_FOUND)} in the report was never paid."
    if number[UNEXPLAINED]:
        return f"{money(UNEXPLAINED)} left, and the recipient is unreadable."
    if number[AMBIGUOUS]:
        return "Some equal payments cannot be told apart."
    if wallet.unexplained:
        return "The balance does not add up."
    return "Every payment is in the report."


def _finding(f, network):
    name = f"Line {f.row.line}: {clean(f.row.payee)}" if f.row else "Not in the report"
    pays = "".join(
        f'<div class="pay">{o.day} &middot; block {o.height} &middot; {amount(o.zats, network)}'
        + (f" &middot; memo: {clean(o.memo)}" if o.memo else "")
        + f"<br>to <code>{clean(o.address)}</code><br>tx <code>{o.txid}</code></div>" for o in f.outputs)
    if f.txid and not f.outputs:
        pays = f'<div class="pay">tx <code>{clean(f.txid)}</code></div>'
    return (f'<article class="card find"><div>{_tag(f.verdict)}<h3>{name}</h3><p>{clean(f.reason[:1].upper() + f.reason[1:])}.</p></div>'
            f'<div class="sum">{amount(f.zats, network)}</div>{pays}</article>')


def _day(f):
    """The report's date, and the real one when they differ by more than the time-zone day."""
    paid = f.outputs[0].day
    return str(f.row.day) if abs((paid - f.row.day).days) <= DATE_SLACK_DAYS else f"{f.row.day}<br>paid {paid}"


def full_page(findings, wallet, anchors):
    net = wallet.network
    flagged = [f for f in findings if f.verdict != PROVEN]
    proven = [f for f in findings if f.verdict == PROVEN]
    body = "<h2>Needs an answer</h2>" + "".join(_finding(f, net) for f in flagged) if flagged else ""
    if proven:
        rows = "".join(
            f'<tr><td>{f.row.line}</td><td>{_day(f)}</td><td>{clean(f.row.payee)}</td>'
            f'<td class="n">{amount(f.zats, net)}</td><td><code title="{f.txid}">{f.txid[:12]}</code></td>'
            f'<td>{clean(f.outputs[0].memo)}</td></tr>' for f in proven)
        body += ('<h2>Proven rows</h2><div class="card wide"><table><tr><th>Line</th><th>Date</th><th>Payee</th>'
                 f'<th class="n">Amount</th><th>Transaction</th><th>Memo</th></tr>{rows}</table></div>')
    balance = {k: getattr(wallet, k) for k in ("opening", "received", "sent", "fees", "closing", "unexplained")}
    undeclared = sum(f.zats for f in findings if f.verdict == UNDECLARED)
    body += "<h2>Where the money went</h2>" + _balance(balance, net, undeclared)
    body += _limits(wallet.pools, False) + "<h2>What was checked</h2>" + _ids([
        ("Wallet key ID", anchors.wallet), ("Blocks", f"{wallet.scanned_from} to {wallet.synced_to}"),
        ("Last block hash", anchors.block_hash), ("Report ID", anchors.report),
        ("Salt (keep private)", anchors.salt), ("Engine", anchors.engine)])
    days = wallet.first_day if wallet.first_day == wallet.last_day else f"{wallet.first_day} to {wallet.last_day}"
    lead = (f"{len(wallet.outputs)} payments, {days} (UTC). "
            f"{len(wallet.internal)} own transfers or change outputs are not counted as spending.")
    tone = "ok" if is_clean(findings, wallet) else "bad"
    return _page(tone, "Full audit (private)", "Full report: private", _headline(findings, wallet), lead,
                 _summary(Counter(f.verdict for f in findings)), body, net,
                 "Private: this page holds names, addresses and memos. Report ID = SHA-256 of the salt and the report file.")


def public_page(facts):
    """Takes PublicFacts only, so it cannot print what it never receives."""
    headline = "The report matches the wallet." if facts.matches else "The report does not match the wallet."
    lead = (f"A spending report was checked against a shielded Zcash wallet with a viewing key. Period: {facts.period}. "
            "Payees, addresses, memos and transactions stay private.")
    rows = "".join(f"<tr><td>{_tag(v)}</td><td>{LABELS[v][1]}</td><td class='n'>{facts.counts[v]}</td></tr>"
                   for v in VERDICTS if facts.counts[v])
    body = f'<h2>What was found</h2><div class="card"><table>{rows}</table></div>' if rows else ""
    body += "<h2>Where the money went</h2>"
    if facts.balance:
        body += _balance(facts.balance, facts.network, facts.undeclared)
    else:
        result = "adds up" if facts.adds_up else "does not add up"
        body += (f'<div class="card">The balance {result}. Totals are hidden: with so few payments '
                 "they would reveal single amounts.</div>")
    body += _limits(facts.pools, True) + "<h2>What was checked</h2>" + _ids([
        ("Wallet key ID", facts.wallet_id), ("Blocks", f"{facts.blocks[0]} to {facts.blocks[1]}"),
        ("Last block hash", facts.block_hash), ("Report ID", facts.report_id), ("Engine", facts.engine)])
    return _page("ok" if facts.matches else "bad", "Public audit", "Public report", headline, lead, _summary(facts.counts), body, facts.network,
                 "The report ID is salted, so it cannot be used to guess the report. "
                 "The full report holds the salt and can prove which file was checked.")
