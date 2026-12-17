"""Two wallets for the web page: an invented treasury and a real one from Zcash testnet."""

import re
from pathlib import Path

from evals.synthetic import report, unified, wallet

FUNDS = 4_000_000_000
PAYMENTS = [
    (2, [("rent", 240_000_000, "Rent December"), ("design", 85_000_000, "Logo")]),
    (5, [("dev", 320_000_000, "Website")]),
    (7, [("SELF", 500_000_000, "")]),
    (9, [("design", 85_000_000, "Banner")]),
    (14, [("print", 12_500_000, "Stickers")]),
]
NAMES = {"rent": "City Space", "design": "Ann Lee", "dev": "Pixel Studio", "print": "Print House", "SELF": "North Agency"}
HONEST = [(day, who, zats, memo, "") for day, outs in PAYMENTS for who, zats, memo in outs if who != "SELF"]


def _reports():
    rent, logo, site, banner, stickers = HONEST
    return {
        "Honest": HONEST,
        "Hide a payment": [rent, logo, banner, stickers],
        "Inflate the rent": [(2, "rent", 290_000_000, "Rent December", ""), logo, site, banner, stickers],
        "Claim one twice": [*HONEST, banner],
        "Pay yourself": [rent, logo, site, (7, "SELF", 500_000_000, "", ""), banner, stickers],
    }


INVENTED = {name: re.sub(r"(\.\d+?)0+,", r"\1,", report(rows, NAMES)) for name, rows in _reports().items()}


TESTNET = Path(__file__).parents[1] / "examples" / "testnet"
FILES = {"Honest": "honest", "Hide a payment": "hidden", "Inflate the rent": "inflated",
         "Claim one twice": "twice", "Pay yourself": "self"}
REPORTS = {
    "example": INVENTED,
    "testnet": {name: (TESTNET / f"{file}.csv").read_text(encoding="utf-8") for name, file in FILES.items()},
}


def build(path):
    return wallet(path, PAYMENTS, funds=FUNDS)
