"""Pair rows with payments so that as many rows as possible get one.

Taking pairs one by one can give a payment to the wrong row and then accuse an honest report.
This is maximum matching in a bipartite graph (Kuhn's algorithm): a new row may move earlier
rows to other payments that fit them too.
"""

from collections import deque


def match(rows, fits, close):
    """Return {row: payment}. Earlier rows have priority.

    `fits[row]` lists payments that fit a row. `close[row]` lists those that also fit by date:
    they are paired first, the others only fill what is left.
    """
    pairs = {}
    for options in (close, fits):
        for row in rows:
            if row not in pairs:
                _add(row, options, pairs)
    return pairs


def _add(start, options, pairs):
    """Find a payment for one row, moving other rows when needed."""
    owner = {payment: row for row, payment in pairs.items()}
    came_from, queue = {}, deque([start])
    while queue:
        row = queue.popleft()
        for payment in options[row]:
            if payment in came_from:
                continue
            came_from[payment] = row
            if payment in owner:
                queue.append(owner[payment])
                continue
            while payment is not None:  # walk back and shift every row on the path
                row = came_from[payment]
                pairs[row], payment = payment, pairs.get(row)
            return


def unclear_groups(pairs, fits, close, payments):
    """Groups where more payments fit than there are rows, as (rows, payments).

    Start from a payment without a row. If a paired row fits it just as well, that row could
    mean either payment, and so could every row reached in the same way.
    """
    owner = {payment: row for row, payment in pairs.items()}
    wanted_by = {}
    for row, payment in pairs.items():
        for option in close[row] if payment in close[row] else fits[row]:
            wanted_by.setdefault(option, []).append(row)
    groups, seen = [], set()
    for first in payments:
        if first in owner or first in seen:
            continue
        rows, found, queue = [], [first], deque([first])
        seen.add(first)
        while queue:
            for row in wanted_by.get(queue.popleft(), []):
                if row not in rows:
                    rows.append(row)
                for payment in [pairs[row], *(p for p in (close[row] if pairs[row] in close[row] else fits[row])
                                              if p not in owner)]:
                    if payment not in seen:
                        seen.add(payment)
                        found.append(payment)
                        queue.append(payment)
        if rows:
            groups.append((rows, found))
    return groups
