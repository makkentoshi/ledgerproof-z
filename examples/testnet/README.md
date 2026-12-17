# A real wallet on Zcash testnet

`watch.db` is a view-only wallet made by Zkool 6.40.0. It holds one incoming and four outgoing transactions of a demo treasury
and no seed or spending key. Testnet coins have no value. The payees are other demo wallets of the author.

The viewing key is public here on purpose, so that anybody can check this example.
**Never publish the viewing key of a real treasury.** It shows the whole history and cannot be taken back.

```bash
python -m ledgerproof_z examples/testnet/watch.db examples/testnet/honest.csv
python -m ledgerproof_z examples/testnet/watch.db examples/testnet/hidden.csv
```

| Report | What the treasurer did | Expected |
|---|---|---|
| `honest.csv` | Told the truth | 4 PROVEN |
| `hidden.csv` | Left out the consultant | UNDECLARED 0.015 |
| `inflated.csv` | Reported 0.03 for a rent of 0.02 | CONTRADICTED |
| `twice.csv` | Listed the stickers twice | NOT_FOUND |
| `self.csv` | Showed a transfer to the treasury as a contractor | CONTRADICTED |

Do not trust our file? Make the same wallet yourself: import `viewing-key.txt` into a testnet Zkool wallet
with birth height 4753152, synchronize it, and use your own database instead of `watch.db`.
