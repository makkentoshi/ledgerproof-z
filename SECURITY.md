# Security

LedgerProof Z checks a treasurer's report against a shielded Zcash wallet. The treasurer is the party who may lie,
so every input they control is treated as hostile: the report, the wallet file and the text inside them.

## Attacks and what stops them

| Attack | What the program does | Proof |
|---|---|---|
| Leave a payment out of the report | UNDECLARED, with block, address, memo and txid | evals, `tests/test_audit.py` |
| Change an amount, an address or a date | CONTRADICTED, down to one zatoshi | evals |
| Claim one payment twice, or invent one | NOT_FOUND | evals |
| Pay yourself and call it a contractor | CONTRADICTED: the address belongs to the treasury | evals |
| Hide a payment among equal payments | AMBIGUOUS, never a false PROVEN | evals, brute-force test of the matching |
| **Delete or edit a payment in the wallet file** | Every spending transaction must add up: notes spent = change + payments + fee. A gap is UNEXPLAINED | `tests/test_tampering.py` |
| **Edit the notes a spend uses up** | Each spend must use up a real note for its exact value, or the file is refused | `tests/test_tampering.py` |
| Delete a whole transaction from the file | Refused: the file is incomplete | `tests/test_tampering.py` |
| Give a key that sees only incoming money | Refused: spending would be invisible | evals |
| Give a wallet that can spend | Refused; the page deletes its uploaded copy | `tests/test_web.py` |
| Script or HTML in a memo, payee or CSV cell | Escaped. Report pages carry no scripts and load nothing | evals, `tests/test_pages.py` |
| Another web site calls the local page (CSRF, DNS rebinding) | Listens on 127.0.0.1 only; checks the Host header and a per-run secret token; strict CSP | `tests/test_web.py` |
| Oversized upload | Refused above 64 MB | `tests/test_web.py` |
| Private data on the public page | Built from a short list of allowed facts; tests search it for every private value | evals: "Public pages with a private value: 0" |

The wallet file is opened read-only, and a test checks that its bytes never change.

## Where trust remains

- **A wallet file forged from scratch.** The consistency checks catch edits to a real file. A treasurer who rewrites every
  note back to the first deposit could make a consistent fake. The defence is the procedure in the README: the auditor
  builds the view-only wallet from the viewing key and synchronizes it from the chain. Never audit a database the
  treasurer hands over.
- **The public page is the auditor's statement,** not a zero-knowledge proof. Anyone with the same viewing key and
  report can recompute it with one command.
- **What the chain cannot show:** payments from another wallet whose key was not given, a false payee name, and goods
  that never arrived.

## Reporting a problem

Open an issue on this repository. Testnet only: the example wallet holds coins with no value.
