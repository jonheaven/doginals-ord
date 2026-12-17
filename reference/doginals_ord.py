#!/usr/bin/env python3
"""Doginals parent/child reference: id field (§1.3), field parsing (§1.2), proof (§2).

No dependencies. From the repo root:

    python3 reference/doginals_ord.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VECTORS = os.path.join(HERE, "..", "vectors")

PARENT, METADATA, METAPROTOCOL, CONTENT_ENCODING = 3, 5, 7, 9
DELEGATE, PROPERTIES, PROPERTY_ENCODING = 11, 17, 19
FIRST_WINS = {METAPROTOCOL, CONTENT_ENCODING, PROPERTY_ENCODING}
JOINED = {METADATA, PROPERTIES}


def encode_id(inscription_id: str) -> bytes:
    """§1.3: txid in internal byte order, index little-endian with trailing zeros trimmed."""
    txid, index = inscription_id.split("i")
    return bytes.fromhex(txid)[::-1] + int(index).to_bytes(4, "little").rstrip(b"\x00")


def decode_id(value: bytes):
    """§1.3. Returns the inscription id, or None when the value is invalid."""
    if not 32 <= len(value) <= 36:
        return None
    rest = value[32:]
    if 0 < len(rest) < 4 and rest[-1] == 0:
        return None  # index not trimmed
    index = int.from_bytes(rest.ljust(4, b"\x00"), "little")
    return value[:32][::-1].hex() + "i" + str(index)


def parse_fields(pushes):
    """§1.2. `pushes` = decoded pushes after the last body chunk (OP_N already as its 1-byte value)."""
    out = {"parents": [], "delegate": None, "metaprotocol": None, "content_encoding": None,
           "property_encoding": None, "metadata": None, "properties": None}
    names = {METAPROTOCOL: "metaprotocol", CONTENT_ENCODING: "content_encoding",
             PROPERTY_ENCODING: "property_encoding", METADATA: "metadata", PROPERTIES: "properties"}
    i = 0
    while i + 1 < len(pushes):
        key, value = pushes[i], pushes[i + 1]
        if len(key) != 1:
            break
        tag = key[0]
        if tag == PARENT:
            parent = decode_id(value)
            if parent is not None:
                out["parents"].append(parent)
        elif tag == DELEGATE:
            if out["delegate"] is None:
                out["delegate"] = decode_id(value)
        elif tag in FIRST_WINS:
            if out[names[tag]] is None:
                out[names[tag]] = value
        elif tag in JOINED:
            out[names[tag]] = (out[names[tag]] or b"") + value
        i += 2
    return out


def prove(child, named, spent):
    """§2. Returns (proven, unproven), both in tag order."""
    held = set(spent)
    proven, unproven = [], []
    for parent in named:
        if parent != child and parent in held and parent not in proven:
            proven.append(parent)
        elif parent not in proven and parent not in unproven:
            unproven.append(parent)
    return proven, unproven


def load(name):
    with open(os.path.join(VECTORS, name), encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    bad = 0

    def fail(*msg):
        nonlocal bad
        bad += 1
        print("FAIL", *msg)

    ids = load("parent_field.json")
    for c in ids["encode"]:
        got = encode_id(c["id"]).hex()
        if got != c["hex"] or decode_id(bytes.fromhex(got)) != c["id"]:
            fail("id encode", c["id"], got)
    for c in ids["decode_invalid"]:
        if decode_id(bytes.fromhex(c["hex"])) is not None:
            fail("id should reject:", c["why"])
    for c in ids["decode_valid"]:
        if decode_id(bytes.fromhex(c["hex"])) != c["id"]:
            fail("id decode:", c["why"])

    for c in load("fields.json")["cases"]:
        got = parse_fields([bytes.fromhex(p) for p in c["pushes"]])
        if got["parents"] != c["parents"]:
            fail("fields:", c["name"], got["parents"])
        for key in ("metaprotocol", "metadata"):
            if key in c and (got[key] or b"").hex() != c[key]:
                fail("fields:", c["name"], key, got[key])

    for c in load("proof.json")["cases"]:
        proven, unproven = prove(c["child"], c["named"], c["spent"])
        if proven != c["proven"] or unproven != c["unproven"]:
            fail("proof:", c["name"], proven, unproven)

    print("ok" if not bad else f"{bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
