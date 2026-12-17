#!/usr/bin/env python3
"""ord field form of an inscription id (tag 3 parent, tag 11 delegate). No dependencies.

    python3 reference/parent_field.py vectors/parent_field.json
"""
import json
import sys


def encode(inscription_id: str) -> bytes:
    txid, index = inscription_id.split("i")
    return bytes.fromhex(txid)[::-1] + int(index).to_bytes(4, "little").rstrip(b"\x00")


def decode(value: bytes):
    """Returns the inscription id, or None when the value is invalid."""
    if not 32 <= len(value) <= 36:
        return None
    rest = value[32:]
    if 0 < len(rest) < 4 and rest[-1] == 0:
        return None  # not trimmed
    index = int.from_bytes(rest.ljust(4, b"\x00"), "little")
    return value[:32][::-1].hex() + "i" + str(index)


def main(path: str) -> int:
    v = json.load(open(path, encoding="utf-8"))
    bad = 0
    for c in v["encode"]:
        got = encode(c["id"]).hex()
        if got != c["hex"] or decode(bytes.fromhex(got)) != c["id"]:
            print("FAIL encode", c["id"], got)
            bad += 1
    for c in v["decode_invalid"]:
        if decode(bytes.fromhex(c["hex"])) is not None:
            print("FAIL should reject:", c["why"])
            bad += 1
    for c in v["decode_valid"]:
        if decode(bytes.fromhex(c["hex"])) != c["id"]:
            print("FAIL decode", c["why"])
            bad += 1
    print("ok" if not bad else f"{bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "vectors/parent_field.json"))
