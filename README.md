# LedgerProof Z

**Try to hide a payment.** LedgerProof Z checks a treasurer's spending report against a shielded Zcash wallet, using only a viewing key.

```bash
python -m ledgerproof_z.web    # the page: edit the report, try to cheat
python -m evals                # 20 tricks and 600 random treasuries, about 20 seconds
```

Needs Python 3.11 or newer and nothing else: no packages, no wallet, no coins, no internet.

**Check the real testnet wallet in one command.** The wallet in `examples/testnet/` holds real shielded testnet payments (transaction ids in section 3).

```bash
python -m ledgerproof_z examples/testnet/watch.db examples/testnet/honest.csv --out result   # matches, exit code 0
python -m ledgerproof_z examples/testnet/watch.db examples/testnet/hidden.csv --out result   # 0.015 TAZ hidden: caught, exit code 1
```

Category: **Records & Verification**

## 1. Team

- Name: makkentoshi
- Role: solo developer
- Earlier win: [LedgerProof](https://github.com/makkentoshi/ledgerproof), my previous project, won **Best Overall Result and 1st place in the Everyday track** at Claude Code Build Day Astana (2 December 2026). LedgerProof Z takes its idea, proving money records against evidence, to shielded Zcash.

## 2. Project Description

- **What problem does your project solve?** A club, fund or DAO keeps its money in a shielded wallet. The treasurer sends a spending report. Outsiders cannot check it, because the chain hides amounts and payees. A viewing key opens the wallet, but somebody still has to compare every line by hand.
- **Who is it for?** Auditors and members of groups that hold ZEC, and treasurers who want to show that their report is true.
- **How does it work?** The auditor gets a viewing key and a CSV report. The program compares each row with the wallet's real payments, looks for payments that the report leaves out, and checks the balance to the last zatoshi. It writes two pages: a full one for the auditor and a public one without names, addresses, memos or transactions.

| Verdict | Meaning |
|---|---|
| PROVEN | Address and amount match a payment, and the memo and txid too when the row gives them |
| UNDECLARED | Money left the wallet and the report does not mention it |
| CONTRADICTED | The payment exists, but the report describes it wrongly |
| NOT_FOUND | The wallet made no such payment, or another row already used it |
| UNEXPLAINED | Money left, but this key cannot read who received it |
| AMBIGUOUS | Several equal payments fit, and the program does not guess |

Plain code decides every verdict. There is no AI model inside the program.

## 3. Zcash Integration

- **How does your project use Zcash?** The unified full viewing key is the whole point: it lets the auditor read *outgoing* shielded payments (recipient, amount, memo) without any power to spend.
- **Which Zcash tools, libraries or protocols does it use?**
  - A view-only wallet made by [Zkool](https://github.com/hhanh00/zkool2) from a unified full viewing key (ZIP 316). Zkool scans the chain and decrypts. This program reads its database in read-only mode.
  - Its own decoder for unified addresses (Bech32m and F4Jumble, ZIP 316), checked with official vectors from `zcash/zcash-test-vectors`. It is needed because the chain shows only the receiver that was paid, while a report holds the full address. Comparing them as text would fail on honest reports.
  - Change and transfers to the treasury itself are recognized and not counted as spending.
- **What information remains private?** The public page has no payee, address, memo or transaction, no exact payment dates, and no totals when there are fewer than 3 payments. The report's hash is salted, so nobody can test guesses about its content.
- **Who can access this information?** Whoever holds the viewing key or the full page. The key shows the wallet's whole history, not only the audited period, and it cannot be taken back.

### Tested on testnet

The program was run on real shielded testnet payments, read through a view-only wallet:

| Transaction | Block | What it tests |
|---|---|---|
| `6ee9c5c75aeb33f123ca897b6841268e94aadbb9d62b7b74e5500ab6d0acebdf` | 4753174 | Two payees in one transaction |
| `09a0f1d3b5750c4ec7aae140effaf60c1bef44ee188fd53177221f564bef5d81` | 4753176 | The payment that the report hides |
| `abfa884836d3bda79db7d4d9a266e4250c9765c1ba117e175cf5867ce47b158c` | 4753179 | A second payment to a known payee |
| `6d0bcf5f6e3041c081b526bcfa05237246aa7aab303f3e7fd9dea853610ed370` | 4753262 | A transfer to the treasury itself |

**Check it yourself:** [`examples/testnet`](examples/testnet) holds this view-only wallet, five reports and the viewing key, so you can also rebuild the wallet from the chain. On the web page, press **Real testnet wallet**.

With the hidden payment left out of the report, the program answered UNDECLARED, 0.015 TAZ. With the honest report, all 4 payments were PROVEN and the balance added up.

## 4. Installation

- **Prerequisites:** Python 3.11 or newer.
- **Dependencies:** none to run the program. `pytest` for the unit tests.
- **Installation steps:** clone this repository and open its folder.

## 5. Running the Project

- **Configuration requirements:** none. Two wallets are built in: an invented treasury and a real one from testnet.

```bash
python -m ledgerproof_z.web
```

The page opens at http://127.0.0.1:8620. Delete a row or change an amount, then press **Check the report**. Switch between **The auditor sees** and **Everyone else sees**.

To audit a real wallet:

1. In Zkool, create an account from the treasurer's unified full viewing key and let it synchronize. Start from a block before the first payment. Make this wallet yourself: a ready-made database could have been changed.
2. Open that database and the CSV on the page, or use the command line:

```bash
python -m ledgerproof_z WALLET.db report.csv --out result
```

This writes `result/full.html` (private) and `result/public.html`. Options: `--from`, `--to`, `--json`, `--show-undeclared`. The exit code is 0 when the report matches, 1 when it does not, 2 when the input cannot be checked.

The CSV needs the columns `date,payee,address,amount_zec`. `memo` and `txid` are optional.

## 6. Testing

```bash
python -m evals                                # no packages needed
python -m pip install pytest
python -m pytest -q
```

- **Expected results:** the evals end with `RESULT: PASS`. They print every trick with its verdict, then the counts for random treasuries, half of them honest and half with one lie. All unit tests pass.
- Try other random treasuries with `python -m evals --random 1000 --seed 42`.
- The first version of the matching accused 36 of 300 honest random treasuries, when several payments were equal. The evals found this. The program now uses maximum matching (`ledgerproof_z/match.py`), which is tested against brute force.

### Trust and safety

Full threat model with the test behind each line: [SECURITY.md](SECURITY.md).

| Risk | What the program does |
|---|---|
| Somebody gives a wallet that can spend | Refuses it, and the web page deletes its uploaded copy |
| A key that sees only incoming money makes an empty report look right | Refuses an incoming-only key |
| A key that cannot read every pool | Both pages name the pools that are not visible |
| A memo or payee name with HTML or control characters | Escapes it. The report pages have no scripts and load nothing |
| Another web site tries to reach the local page | Listens on this computer only and checks the host name and a secret token |
| Private data on the public page | The public page is built from a short list of allowed facts. Tests search it for private values |
| The treasurer edits the wallet file to hide a payment | Each spending transaction must add up (notes spent = change + payments + fee), and each spend must use up a real note for its exact value. A fee above the ZIP 317 standard is not accepted as a fee. This catches crude edits, not every edit: always build the wallet yourself ([SECURITY.md](SECURITY.md)) |

## 7. Project Limitations

- **What it cannot catch:** payments from another wallet whose key was not given, a false payee name (the chain knows addresses, not people), and real payments for goods that never arrived.
- The public page is the auditor's statement. It is not a zero-knowledge proof.
- Totals on the public page are exact when there are 3 or more payments.
- **Incomplete features:** it reads Zkool databases only (tested with version 6.40.0), one account at a time.
- **Known issues:** a payment made long before or after the date in the report is still PROVEN. The full page shows both dates.

## 8. Demo

- Video presentation (1:40, English voice, captions): https://github.com/makkentoshi/ledgerproof-z/blob/main/demo/ledgerproof-z-demo.mp4 . It shows the real program on the testnet wallet in `examples/testnet/`. Voice and music are AI-generated.
- Link to your application (if available): Not applicable. It runs on your own computer, because an auditor should not upload a viewing key to somebody's server.

---

## What was built before the event

Design, viewing-key test on testnet, matching, both pages, evals and the web page were built on 16 and 17 December 2026, before Build Weekend. The demo video and this README were finished on 17 December. Anything changed during 19 and 20 December appears in the commits of those days.

## Use of AI

Claude Code wrote most of the code, tests and documents. Gemini was used for research and criticism of the idea. My own part: the idea is mine. I did the research, and I set up and connected the Zcash wallet myself. I set the direction and approved what went into the repository.

## Earlier work and licenses

- The idea grows out of [LedgerProof](https://github.com/makkentoshi/ledgerproof), my earlier project that checks financial documents (Best Overall, Claude Code Build Day Astana 2026). No code was copied from it.
- Zkool is a separate program and is not included here. The test vectors come from `zcash/zcash-test-vectors`.
- License: MIT, see [LICENSE](LICENSE).
