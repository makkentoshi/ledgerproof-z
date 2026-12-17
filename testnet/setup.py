"""Create the demo wallets once. The seed stays inside the treasury server and is never read."""

import json
from pathlib import Path

import zk

height = zk.gql("treasury", "{ currentHeight }")["currentHeight"]
treasury = zk.create("treasury", "treasury", birth=height - 5)
key = zk.gql("treasury", "query($i: Int!) { unifiedFullViewingKey(idAccount: $i) }", i=treasury)
watch = zk.create("watch", "audit", key=key["unifiedFullViewingKey"], birth=height - 5)
payees = {name: zk.create("payees", name, birth=height - 5) for name in ("rent", "design", "unknown")}
out = {
    "treasury": {"id": treasury, "address": zk.address("treasury", treasury)},
    "watch": {"id": watch, "address": zk.address("watch", watch)},
    "payees": {n: {"id": i, "address": zk.address("payees", i)} for n, i in payees.items()},
    "birth": height - 5,
}
Path(__file__).parents[1].joinpath("local", "wallets.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
print("same address in both wallets:", out["treasury"]["address"] == out["watch"]["address"])
