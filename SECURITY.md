# Security

LedgerProof Z checks a treasurer's report against a shielded Zcash wallet. The treasurer is the party who may lie,
so every input they control is treated as hostile: the report, the wallet file and the text inside them.

## Attacks and what stops them

| Attack | What the program does | Proof |
|---|---|---|
| Leave a payment out of the report | UNDECLARED, with block, address, memo and txid | evals, `tests/test_audit.py` |
| Change an amount or an address in the report | CONTRADICTED, down to one zatoshi | evals |
| Change a date in the report | Still PROVEN when address and amount match; the full page shows both dates | `tests/test_tampering.py` |
| Claim one payment twice, or invent one | NOT_FOUND | evals |
| Pay yourself and call it a contractor | CONTRADICTED: the address belongs to the treasury | evals |
| Hide a payment among equal payments | AMBIGUOUS, never a false PROVEN | evals, brute-force test of the matching |
| **Delete a payment or change its amount in the wallet file** | Every spending transaction must add up: notes spent = change + payments + fee. A gap is UNEXPLAINED | `tests/test_tampering.py` |
| **Edit the notes a spend uses up** | Each spend must use up a real note for its exact value, or the file is refused | `tests/test_tampering.py` |
| **Delete a payment and call it a network fee** | Anything above the standard fee (ZIP 317: 5000 zatoshi per action) is not accepted as a fee and is UNEXPLAINED | `tests/test_tampering.py` |
| Delete a whole transaction from the file | Refused: the file is incomplete | `tests/test_tampering.py` |
| Give a key that sees only incoming money | Refused: spending would be invisible | evals |
| Give a wallet that can spend | Refused; the page deletes its uploaded copy | `tests/test_web.py` |
| Script or HTML in a memo, payee or CSV cell | Escaped. Report pages carry no scripts and load nothing | evals, `tests/test_pages.py` |
| Another web site calls the local page (CSRF, DNS rebinding) | Listens on 127.0.0.1 only; checks the Host header and a per-run secret token; strict CSP | `tests/test_web.py` |
| Oversized upload | Refused above 64 MB | `tests/test_web.py` |
| Private data on the public page | Built from a short list of allowed facts; tests search it for every private value | evals: "Public pages with a private value: 0" |

The wallet file is opened read-only, and a test checks that its bytes never change.

## Where trust remains

- **A wallet file from the treasurer.** The checks above catch crude edits, not every edit. They do not catch a payee
  address, memo or date changed in both the file and the report, value moved between two payments of one transaction,
  an amount small enough to pass as a normal fee, or a file forged consistently back to the first deposit. The defence
  is the procedure in the README: the auditor builds the view-only wallet from the viewing key and synchronizes it from the chain. Never audit a database the
  treasurer hands over.
- **The public page is the auditor's statement,** not a zero-knowledge proof. Anyone with the same viewing key and
  report can recompute it with one command.
- **What the chain cannot show:** payments from another wallet whose key was not given, a false payee name, and goods
  that never arrived.

## Corrections

- **After the submitted commit `e3741d4`:** a Zcash Build Weekend judge deleted a payment, raised that transaction's fee by
  the same amount, and the report passed. This file had said such edits were caught; the test raised the fee by only
  1 zatoshi. A date row was also wrong. The fee rule and a test of the full attack were added, and the limits above are now stated. Thank you.

## Reporting a problem

Open an issue on this repository. Testnet only: the example wallet holds coins with no value.
