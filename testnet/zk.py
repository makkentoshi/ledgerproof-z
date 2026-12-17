"""Tiny client for the three local testnet wallet servers started by up.sh."""

import json
import urllib.request

PORTS = {"treasury": 8001, "watch": 8002, "payees": 8003}


def gql(server, query, **variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORTS[server]}/graphql", body, {"content-type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise RuntimeError(answer["errors"][0]["message"])
    return answer["data"]


def create(server, name, key=None, birth=None):
    return gql(server, "mutation($a: NewAccount!) { createAccount(newAccount: $a) }",
               a={"name": name, "key": key, "aindex": 0, "birth": birth})["createAccount"]


def address(server, account):
    found = gql(server, "query($i: Int!) { addressByAccount(idAccount: $i) { ua } }", i=account)
    return found["addressByAccount"]["ua"]


def sync(server, account):
    return gql(server, "mutation($i: Int!) { synchronizeAccount(idAccount: $i) }", i=account)


def state(server, account):
    return gql(server, """query($i: Int!) {
        balanceByAccount(idAccount: $i) { height total sapling orchard ironwood }
        transactionsByAccount(idAccount: $i) { txid height value fee } }""", i=account)


def pay(account, recipients, confirmations=1):
    rows = [{"address": a, "amount": amount, "memo": memo} for a, amount, memo in recipients]
    return gql("treasury", "mutation($i: Int!, $p: Payment!) { pay(idAccount: $i, payment: $p) }",
               i=account, p={"recipients": rows, "confirmations": confirmations})["pay"]
