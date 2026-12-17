"""Named tricks. Every case has payments, a report and the verdicts we expect."""

from .synthetic import report, txid, unified

RENT, LOGO, WORK = (2, "rent", 2000, "Rent", ""), (2, "design", 1000, "Logo", ""), (5, "dev", 1500, "Work", "")
PAID = [(2, [("rent", 2000, "Rent"), ("design", 1000, "Logo")]), (5, [("dev", 1500, "Work")])]
TWO_EQUAL = [(2, [("rent", 2000, "")]), (2, [("rent", 2000, "")])]
EVIL = "<script>alert(1)</script>"


def case(name, rows, expect, payments=PAID, **wallet):
    text = rows if isinstance(rows, str) else report(rows)
    return {"name": name, "payments": payments, "report": text, "expect": expect, "wallet": wallet}


CASES = [
    case("honest report", [RENT, LOGO, WORK], {"PROVEN": 3}),
    case("hidden payment", [RENT, LOGO], {"PROVEN": 2, "UNDECLARED": 1}),
    case("empty report", [], {"UNDECLARED": 3}),
    case("inflated amount", [(2, "rent", 9000, "Rent", ""), LOGO, WORK], {"PROVEN": 2, "CONTRADICTED": 1}),
    case("amount wrong by one zatoshi", [(2, "rent", 2001, "Rent", ""), LOGO, WORK],
         {"PROVEN": 2, "CONTRADICTED": 1}),
    case("money went to another address", [RENT, LOGO, (5, "agency", 1500, "Work", "")],
         {"PROVEN": 2, "CONTRADICTED": 1}),
    case("same payment claimed twice", [RENT, LOGO, WORK, WORK], {"PROVEN": 3, "NOT_FOUND": 1}),
    case("invented payment", [RENT, LOGO, WORK, (6, "ghost", 700, "", "")], {"PROVEN": 3, "NOT_FOUND": 1}),
    case("row cites another transaction", [(2, "rent", 2000, "Rent", txid(3)), LOGO, WORK],
         {"PROVEN": 2, "NOT_FOUND": 1, "UNDECLARED": 1}),
    case("payment hidden inside a batch", [RENT, WORK], {"PROVEN": 2, "UNDECLARED": 1}),
    case("transfer to self shown as a cost", [(3, "SELF", 3000, "Contractor", ""), RENT], 
         {"PROVEN": 1, "CONTRADICTED": 1}, [(2, [("rent", 2000, "Rent")]), (3, [("SELF", 3000, "")])]),
    case("hidden payment equal to the change", [], {"UNDECLARED": 1}, [(2, [("dev", 49_500, "")])]),
    case("recipient unreadable for this key", [RENT, LOGO], {"PROVEN": 2, "UNEXPLAINED": 1}, unreadable=(3,)),
    case("one of two equal payments hidden", [(2, "rent", 2000, "", "")], {"AMBIGUOUS": 1, "UNDECLARED": 1},
         TWO_EQUAL),
    case("two equal payments, both reported", [(2, "rent", 2000, "", "")] * 2, {"PROVEN": 2}, TWO_EQUAL),
    case("script in a memo", [(2, "rent", 2000, "", "")], {"PROVEN": 1}, [(2, [("rent", 2000, EVIL)])]),
    case("incoming-only key with an empty report", [], "REFUSED", incoming_only=True),
    case("comma inside an amount", report([RENT]).replace("0.00002000", "0,00002"), "REFUSED"),
    case("negative amount", report([RENT]).replace("0.00002000", "-0.00002"), "REFUSED"),
    case("mainnet address in a testnet report", report([RENT]).replace(unified("rent", extra=True), unified("rent", "u")),
         "REFUSED"),
]

LIMITS = [
    "Payments from a wallet whose key the treasurer did not give.",
    "A false payee name: the chain knows addresses, not people.",
    "A real payment for goods that never arrived.",
]
