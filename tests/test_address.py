import pytest

from ledgerproof_z.address import ORCHARD, SAPLING, P2PKH, decode
from evals.synthetic import receiver, unified

# Official vectors: zcash/zcash-test-vectors, unified_address.json
VECTORS = [
    ("u1l8xunezsvhq8fgzfl7404m450nwnd76zshscn6nfys7vyz2ywyh4cc5daaq0c7q2su5lqfh23sp7fkf3kt27ve5948mzpfdvckzaect2jtte308mkwlycj2u0eac077wu70vqcetkxf",
     "7bb83570b8fae146e03c5331a020b1e0892f631d",
     "d8ef8293d26de832e7193f296ba1922d90f122c6135bc231eebd91efdb03b1a8606771cd4fd6480574d43e"),
    ("u1fl5mprj0t9p4jg92hjjy8q5myvwc60c9wv0xachauqpn3c3k4xwzlaueafq27dcg7tzzzaz5jl8tyj93wgs983y0jq0qfhzu6n4r8rakpv5f4gg2lrw4z6pyqqcrcqx04d38yunc6je",
     "a7244a362f49f29644a955cf0039b88a61657861",
     "435b0bbc95b5b7d52531a3944f2b85603ee22aaf850963bc156eb561edf2cbe7cf0e770e393ae5d7049026"),
]


@pytest.mark.parametrize("text,p2pkh,sapling", VECTORS)
def test_official_vectors(text, p2pkh, sapling):
    assert decode(text) == ("main", {(P2PKH, bytes.fromhex(p2pkh)), (SAPLING, bytes.fromhex(sapling))})


def test_full_and_chain_form_share_a_receiver():
    full, chain = decode(unified("ann", extra=True))[1], decode(unified("ann"))[1]
    assert unified("ann", extra=True) != unified("ann")
    assert full & chain == {(ORCHARD, receiver("ann"))}


def test_transparent_address():
    assert decode("t1Hsc1LR8yKnbbe3twRp88p6vFfC5t7DLbs")[0] == "main"


@pytest.mark.parametrize("bad", ["", "t", "t1", "utest1", "hello", "t1Hsc1LR8yKnbbe3twRp88p6vFfC5t7DLbt",
                                 "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", "t" + "z" * 5000])
def test_bad_addresses_raise_value_error(bad):
    with pytest.raises(ValueError):
        decode(bad)


def test_one_changed_letter_is_rejected():
    good = unified("ann")
    for i in range(6, len(good), 7):
        with pytest.raises(ValueError):
            decode(good[:i] + ("q" if good[i] != "q" else "p") + good[i + 1:])
