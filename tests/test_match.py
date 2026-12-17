import itertools
import random

from ledgerproof_z.match import match, unclear_groups


def test_earlier_row_moves_to_make_room():
    fits = {"any": [1, 2], "only1": [1]}
    assert match(["any", "only1"], fits, fits) == {"any": 2, "only1": 1}


def test_close_dates_are_paired_first():
    assert match(["a"], {"a": [1, 2]}, {"a": [2]}) == {"a": 2}
    assert unclear_groups({"a": 2}, {"a": [1, 2]}, {"a": [2]}, [1, 2]) == []


def test_unclear_group_reaches_through_rows():
    fits = {"a": [1, 2], "b": [2, 3]}
    pairs = match(["a", "b"], fits, fits)
    (rows, payments), = unclear_groups(pairs, fits, fits, [1, 2, 3])
    assert sorted(rows) == ["a", "b"] and sorted(payments) == [1, 2, 3]


def test_thousands_of_equal_payments():
    fits = {n: list(range(n % 7, 600)) for n in range(600)}
    assert len(match(list(fits), fits, fits)) == 600


def test_against_brute_force():
    rng = random.Random(7)
    for _ in range(300):
        rows, payments = range(rng.randint(1, 4)), range(rng.randint(1, 5))
        fits = {r: [p for p in payments if rng.random() < .5] for r in rows}
        best, sure = 0, set(payments)
        for choice in itertools.product(*([None, *fits[r]] for r in rows)):
            used = [p for p in choice if p is not None]
            if len(used) != len(set(used)) or len(used) < best:
                continue
            if len(used) > best:
                best, sure = len(used), set(payments)
            sure &= set(used)  # payments used by every best pairing
        pairs = match(list(rows), fits, fits)
        unclear = {p for _, found in unclear_groups(pairs, fits, fits, payments) for p in found}
        assert len(pairs) == best and all(pairs[r] in fits[r] for r in pairs)
        if best:
            assert set(pairs.values()) - unclear == sure
