# Doginals parent/child, the ord way

**A child inscription names its parent, and its reveal spends the parent. That spend is the proof.**

This page defines how a Doginal declares a parent, how an indexer decides the parent is real, and
how a wallet builds the transactions. It follows modern [ord](https://github.com/ordinals/ord)
(`src/inscriptions/tag.rs`) and leaves Dogecoin's numbering alone: no inscription number, id,
content type or body changes, and nothing needs an activation height.

| | |
| ---: | --- |
| **Status** | Live on mainnet. First parent/child pair: parent block 6,502,039, child block 6,502,665 ([below](#mainnet-example)) |
| **Indexers** | dogex · [thedoginalsexplorer.com](https://thedoginalsexplorer.com) ([indexers PR #1](https://github.com/thedoginalsexplorer/indexers/pull/1)) |
| **Activation height** | None (see [Why no activation height](#why-no-activation-height)) |
| **License** | [CC0 1.0](LICENSE) (public domain) |

## The rule in one paragraph

After the last body chunk of a Doginal, the envelope may carry ord's parent field: the 1-byte tag
`3` followed by the parent's inscription id. A parent counts **only if the child's reveal
transaction spends an output that holds the parent inscription**. A parent the envelope names but
the reveal does not spend is an *unproven* claim: indexers may show it as one, but it never makes a
child link. Holding the parent is the only way to give it children, so nobody needs an allowlist, a
registry or a server.

## 1. The parent field

### 1.1 Where it goes

A classic Doginals envelope is a run of pushes in **input 0's scriptSig**:

```
"ord"  <piece count>  <content type>  <countdown> <chunk>  …  0 <last chunk>   [ tag value ]…   <redeem script…>
```

Fields go **after the last chunk**, as `(1-byte tag, value)` pairs:

```
… 0 <last chunk>  03 <parent id>  03 <second parent id>  07 <metaprotocol> …
```

Put them before the body and the inscription is lost: ord-dogecoin (wonky) reads a tag in that spot
as the next countdown number, so the envelope never parses. After the body, ord-dogecoin (and
wonky-dogeord) parse the pairs but use only the delegate (tag 11): `Tag::Parent` is declared and
unused. So they cannot add, remove or renumber anything.

The same trailing pairs carry ord's other fields. Readers SHOULD handle them all the same way:

| Tag | Field | Rule |
| ---: | --- | --- |
| 3 | parent | may repeat; one id per push |
| 5 | metadata (CBOR) | chunked: join every push in order |
| 7 | metaprotocol | first one wins |
| 9 | content encoding | first one wins |
| 11 | delegate | first valid one wins |
| 17 | properties (CBOR, galleries) | chunked: join every push in order |
| 19 | property encoding | first one wins |

Readers skip unknown tags and stop at the first push that is not exactly 1 byte where a tag is
expected.

### 1.2 Encoding an inscription id

ord's field form: the txid's 32 bytes in **internal byte order** (the displayed hex, reversed),
then the index as little-endian bytes with trailing zero bytes trimmed.

- `…i0` is 32 bytes (the index is dropped entirely).
- `…i1` is 33 bytes, ending `01`.
- A value shorter than 32 or longer than 36 bytes is invalid. With 1 to 3 index bytes, a last byte
  of `00` is invalid (it was not trimmed).

Vectors: [vectors/parent_field.json](vectors/parent_field.json). Check them with
`python3 reference/parent_field.py vectors/parent_field.json` (no dependencies).

## 2. Proving a parent

For every new inscription, an indexer:

1. Reads the parent ids from tag `3`, in order.
2. Collects the inscriptions held by **all inputs** of the reveal transaction (by ord-dogecoin's
   sat flow, the same tracking that decides ownership).
3. Keeps a named parent as **proven** only if it is in that set. Ignores the inscription itself as
   its own parent, and counts a repeated parent once.
4. Stores the other named parents as `unproven_parents`. They give no child link and no collection
   membership.

A proven parent gets the child in its children list. `/r/children/{id}` and `/r/parents/{id}` work
as in ord.

## 3. Building it (wallets)

ord-dogecoin always inscribes on the **first koinu of input 0**, so input 0 is the child's P2SH
envelope and the parent has to come in after it. The layout we use:

```
commit:  inputs  [funding…]
         outputs [0] P2SH lock, 0.001 Ð (the child's postage)
                 [1] fee coin F, ≥ 0.01 Ð (pays the reveal's whole fee)
                 [2] change

reveal:  inputs  [0] commit:0       the envelope (scriptSig), 0.001 Ð
                 [1] parent coin    the parent inscription
                 [2] commit:1       fee coin F
         outputs [0] child          0.001 Ð to the inscriber
                 [1] parent back    the parent coin's exact value, to the inscriber
```

With ord's first-in, first-out koinu flow, input 0's koinu land in output 0 (the child), and the
parent coin's koinu land in output 1, at offset 0. The fee coin goes last, so the miner's fee comes
out of it and a parent can never be paid to the miner. Several parents follow input 1 in order, and
each one returns on its own output. Every parent coin must be spendable by the inscriber's key.

Before signing, check that each parent's first koinu lands at offset 0 of its own output: the sum
of the input values before it must equal the sum of the output values before its output.

### 3.1 Fees (or Core will refuse it)

Dogecoin Core charges more than a fee rate. For **each** transaction:

```
required fee = ceil(bytes × 0.01 Ð/kB)
             + 0.01 Ð × (spendable outputs under 0.01 Ð)
```

Never make an output under 0.001 Ð: it is non-standard and never relays.

- **Commit:** the 0.001 Ð P2SH output is under 0.01 Ð, so the commit owes **+0.01 Ð** on top of
  its size fee. The fee coin is at least 0.01 Ð, so it adds nothing.
- **Reveal:** the 0.001 Ð child and a 0.001 Ð parent are both under 0.01 Ð, so the reveal owes
  **+0.02 Ð** (+0.01 Ð per extra small parent) on top of its size fee. All of it comes from the fee
  coin F, so size F for it.

Smallest case, one 0.001 Ð parent: a ~257-byte commit needs at least 0.00257 + 0.01 = **0.01257 Ð**,
and a reveal of B bytes needs `ceil(B × 0.01 Ð/kB) + 0.02 Ð`. The first try of the mainnet example
missed the commit's +0.01 Ð and every Core node refused it.

## 4. Why no activation height

Nothing here changes what ord-dogecoin already decides. The fields sit where ord-dogecoin never
reads, so every inscription keeps its id and number, and an indexer that ignores this spec stays in
agreement with one that implements it about everything else. Provenance is extra information next
to the existing index.

So there is no fork and no flag day. Any Doginal, at any height, that names a parent and spends it
has that parent.

### 4.1 Do indexers need to replay history?

Not from block 0. Doginals start at block 4,600,000 (ord-dogecoin's first inscription height), so
nothing earlier can matter.

- **Going forward:** an indexer that adds this reads it from the next block on. Nothing else to do.
- **History:** a child made before an indexer added support is only found by reading the old
  reveals again. A full replay is not needed: read only the transaction that completes each
  inscription (the tags follow the last chunk) and check its inputs for the named parents.
  thedoginalsexplorer's indexer does exactly that as a one-off background pass (`ord_fields.rs`).
- In practice, older Doginals wallets never wrote tag 3, so a history pass is expected to find
  little or nothing. It is there for completeness.

## 5. Out of scope

These parts of modern ord do not fit ord-dogecoin's numbering, so they are not part of this spec:
the pointer (tag 2), several inscriptions in one reveal (`i1`, `i2`, …), cursed inscriptions, and
anything that needs witness or taproot data.

## Indexer support

| Indexer | Numbers | Parent/child links |
| --- | --- | --- |
| wonky-dogeord / ord-dogecoin (and sites built on them) | unchanged | not read: the inscription is valid and numbered, the parent link is not shown |
| dogex | unchanged | yes, from 2026-12-11 |
| thedoginalsexplorer.com | unchanged | yes, with a history pass |

Adding it to a wonky-based indexer means reading tag 3 where it already reads tag 11, then applying
§2 when the reveal is indexed.

## Mainnet example

Three text inscriptions, all owned by the same wallet:

| | Inscription | Block |
| --- | --- | ---: |
| Parent | [`32b14869…acdc65i0`](https://thedoginalsexplorer.com/inscription/32b14869bf1bd8fd8d7b90669fff93f9ad2e8345203610a9c873c5a829acdc65i0) (#180,335,806) | 6,502,039 |
| Child | [`be2ad828…220559i0`](https://thedoginalsexplorer.com/inscription/be2ad828685d5d43b47674513f02636226f5bb3be76f03cce77bea4857220559i0) (#180,337,492) | 6,502,665 |
| Gallery | [`d5bdf227…7096eei0`](https://thedoginalsexplorer.com/inscription/d5bdf22754558ec29d96f3d4a5b2a6475f66a3d3704400f2dfc078fa617096eei0) (#180,337,535), names both (tag 17) | 6,502,675 |

The child's reveal (`be2ad828…`) spends the parent, and the parent now sits at
`be2ad828…220559:1:0`: handed back at offset 0 of output 1, exactly as in §3. The child's tag 3
value is `65dcac29a8c573c8a910362045832eadf993ff9f66907b8dfdd81bbf6948b132`.

## Author

Jon Heaven: GitHub [@jonheaven](https://github.com/jonheaven) · X [@jontype](https://x.com/jontype)
