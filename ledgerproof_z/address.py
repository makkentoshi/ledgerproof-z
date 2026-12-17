"""Decode Zcash addresses into the receivers they contain.

A report usually holds a full unified address. The chain shows only the receiver that was
paid. So two addresses are compared by receiver, never as text.
"""

import hashlib

P2PKH, P2SH, SAPLING, ORCHARD = 0, 1, 2, 3
BECH32M = 0x2BC830A3
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
UNIFIED = {"u": "main", "utest": "test"}
SAPLING_HRP = {"zs": "main", "ztestsapling": "test"}
TEX_HRP = {"tex": "main", "textest": "test"}
TRANSPARENT = {
    b"\x1c\xb8": ("main", P2PKH), b"\x1c\xbd": ("main", P2SH),
    b"\x1d\x25": ("test", P2PKH), b"\x1c\xba": ("test", P2SH),
}
LENGTHS = {P2PKH: 20, P2SH: 20, SAPLING: 43, ORCHARD: 43}


def decode(text):
    """Return (network, frozenset of (type, bytes)). Raise ValueError if the address is invalid."""
    if text[:1] == "t" and not text.startswith("tex"):
        return _transparent(text)
    hrp, checksum, data = _bech32(text)
    if hrp in UNIFIED and checksum == BECH32M:
        return UNIFIED[hrp], _unified(hrp, data)
    if hrp in SAPLING_HRP and checksum == 1 and len(data) == 43:
        return SAPLING_HRP[hrp], frozenset({(SAPLING, data)})
    if hrp in TEX_HRP and checksum == BECH32M and len(data) == 20:
        return TEX_HRP[hrp], frozenset({(P2PKH, data)})
    raise ValueError("not a supported Zcash address")


def _transparent(text):
    number = 0
    for char in text:
        if char not in BASE58:
            raise ValueError("not a supported Zcash address")
        number = number * 58 + BASE58.index(char)
    if number >= 1 << 208:
        raise ValueError("transparent address has the wrong length")
    raw = number.to_bytes(26, "big")
    body, check = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != check:
        raise ValueError("address checksum does not match")
    if body[:2] not in TRANSPARENT:
        raise ValueError("not a supported Zcash address")
    network, kind = TRANSPARENT[body[:2]]
    return network, frozenset({(kind, body[2:])})


def _bech32(text):
    if text != text.lower() and text != text.upper():
        raise ValueError("address mixes upper and lower case")
    hrp, sep, tail = text.lower().rpartition("1")
    if not sep or not hrp or len(tail) < 6 or any(c not in CHARSET for c in tail):
        raise ValueError("not a supported Zcash address")
    values = [CHARSET.index(c) for c in tail]
    check = 1
    for value in [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + values:
        top, check = check >> 25, (check & 0x1FFFFFF) << 5 ^ value
        for i, generator in enumerate((0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)):
            check ^= generator if top >> i & 1 else 0
    if check not in (1, BECH32M):
        raise ValueError("address checksum does not match")
    bits = "".join(f"{v:05b}" for v in values[:-6])
    whole = len(bits) // 8 * 8
    if len(bits) - whole > 4 or "1" in bits[whole:]:
        raise ValueError("address has bad padding")
    return hrp, check, bytes(int(bits[i:i + 8], 2) for i in range(0, whole, 8))


def _unified(hrp, data):
    if len(data) < 48:
        raise ValueError("unified address is too short")
    raw = _f4jumble_inverse(data)
    if raw[-16:] != hrp.encode().ljust(16, b"\0"):
        raise ValueError("unified address has bad padding")
    raw, found = raw[:-16], {}
    while raw:
        if len(raw) < 2 or raw[0] >= 253 or raw[1] >= 253 or len(raw) < 2 + raw[1]:
            raise ValueError("unified address is malformed")
        kind, value, raw = raw[0], raw[2:2 + raw[1]], raw[2 + raw[1]:]
        if kind in found or len(value) != LENGTHS.get(kind, len(value)):
            raise ValueError("unified address is malformed")
        found[kind] = value
    known = frozenset((k, v) for k, v in found.items() if k in LENGTHS)
    if not known:
        raise ValueError("unified address has no supported receiver")
    return known


def _f4jumble_inverse(data):
    """Undo F4Jumble (ZIP 316): a four-round Feistel network over BLAKE2b."""
    left = min(64, len(data) // 2)
    right = len(data) - left

    def h(i, part):
        person = b"UA_F4Jumble_H" + bytes([i, 0, 0])
        return hashlib.blake2b(part, digest_size=left, person=person).digest()

    def g(i, part):
        out = b"".join(
            hashlib.blake2b(part, person=b"UA_F4Jumble_G" + bytes([i]) + j.to_bytes(2, "little")).digest()
            for j in range((right + 63) // 64)
        )
        return out[:right]

    def xor(x, y):
        return bytes(p ^ q for p, q in zip(x, y))

    c, d = data[:left], data[left:]
    y = xor(c, h(1, d))
    x = xor(d, g(1, y))
    a = xor(y, h(0, x))
    return a + xor(x, g(0, a))
