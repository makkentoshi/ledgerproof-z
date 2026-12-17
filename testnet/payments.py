"""Make the demo payments on testnet: one batch, one the report will hide, one ordinary."""

import json
import time
from pathlib import Path

import zk

local = Path(__file__).parents[1] / "local"
wallets = json.loads((local / "wallets.json").read_text())
to = {name: w["address"] for name, w in wallets["payees"].items()}
account = wallets["treasury"]["id"]
plan = [
    ("batch", [(to["rent"], "0.02", "Rent December"), (to["design"], "0.01", "Logo design")]),
    ("hidden", [(to["unknown"], "0.015", "Consulting")]),
    ("ordinary", [(to["design"], "0.005", "Stickers")]),
]
log_file = local / "payments.json"
done = json.loads(log_file.read_text()) if log_file.exists() else {}
for name, recipients in plan:
    if name in done:
        continue
    txid = zk.pay(account, recipients)
    done[name] = txid
    log_file.write_text(json.dumps(done, indent=2))
    print(name, txid, flush=True)
    for _ in range(60):
        time.sleep(12)
        zk.sync("treasury", account)
        if any(t["txid"] == txid for t in zk.state("treasury", account)["transactionsByAccount"]):
            break
    else:
        raise SystemExit(f"{name}: not mined after 12 minutes")
print(json.dumps(zk.state("treasury", account), indent=1))
