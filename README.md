# Doginals parent/child, the ord way

**A child inscription names its parent, and the child's reveal spends the parent. That spend is the
proof.**

This spec defines how a Doginal names a parent, how an indexer decides the parent is real, and how
a wallet builds it. It follows modern [ord](https://github.com/ordinals/ord)
(`src/inscriptions/tag.rs`) and leaves ord-dogecoin's numbering alone: no inscription id, number,
content type or body changes.

| | |
| ---: | --- |
| **Status** | Live on mainnet. First child: block 6,502,665 ([example](#mainnet-example)) |
| **Activation height** | **6,500,000** (mainnet). No proven child exists before it, checked against all of Doginals history ([§5](#5-activation-height-6500000)) |
| **Indexers** | dogex · [thedoginalsexplorer.com](https://thedoginalsexplorer.com) ([indexers PR #1](https://github.com/thedoginalsexplorer/indexers/pull/1)) · [support table](#6-indexer-support) |
| **Vectors** | [vectors/](vectors/), checked by `python3 reference/doginals_ord.py` (no dependencies) |
| **License** | [CC0 1.0](LICENSE) (public domain) |

The key words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.

## The rule in one paragraph

After the last body chunk, a Doginals envelope may carry ord's parent field: tag `3` and the
parent's inscription id. A parent counts **only if the transaction that reveals the child spends an
output holding the parent inscription**. A named parent that is not spent is an *unproven* claim. It
never creates a child link or any kind of membership. Only the holder of a parent can give it
children, so no allowlist, registry or server is involved.

## Terms

- **Reveal transaction**: the transaction whose input 0 completes the child's envelope. For a
  one-transaction Doginal it is the only one. For a multi-transaction Doginal it is the last one,
  the transaction ord-dogecoin creates the inscription in. (Its id is still `<first piece's
  txid>i0`, as ord-dogecoin numbers it.)
- **Inscription id field**: ord's byte form of an id ([§1.3](#13-inscription-id-field)).
- **Holds**: an output holds an inscription when ord-dogecoin's koinu tracking puts the inscription
  in that output.

## 1. Reading the fields

### 1.1 Where they are

A classic Doginals envelope is a run of pushes in input 0's scriptSig. After the body come any
fields, then the signature and the redeem script:

```
"ord" <pieces> <content type> <countdown> <chunk> … 0 <last chunk>   03 <parent> 03 <parent> 07 <metaprotocol> …   <sig> <redeem script>
                                                                     └─────────── fields ───────────┘
```

Fields MUST come after the last chunk, in the scriptSig of the reveal transaction. Put before the
body, ord-dogecoin reads the tag as the next countdown and the inscription is never created.

### 1.2 Parsing (normative)

Decode the scriptSig into pushes as ord-dogecoin does: `OP_0` is an empty push, and `OP_1` to
`OP_16` are the 1-byte values `01` to `10`. So the tag may be written as `OP_3` or as a 1-byte push
of `03`. Both are tag 3.

Starting at the first push after the last chunk, read pairs `(key, value)`:

1. If fewer than two pushes are left, stop.
2. If `key` is not exactly 1 byte long, stop.
3. Otherwise record `(key, value)` and move on two pushes.

The signature and redeem script are read as pushes too. Neither is 1 byte, so reading stops at the
signature in a well-formed envelope. A lone key just before the signature pairs with the signature:
the result is a 71 to 73 byte value, which is never a valid id (§1.3), so it can never make a
parent.

| Tag | Field | Rule |
| ---: | --- | --- |
| 3 | parent | MAY repeat. Each value is decoded as an id field; values that do not decode are dropped |
| 5 | metadata (CBOR) | join every value in order |
| 7 | metaprotocol | first one wins |
| 9 | content encoding | first one wins |
| 11 | delegate | first valid id wins |
| 17 | properties (CBOR, galleries) | join every value in order |
| 19 | property encoding | first one wins |

Readers MUST skip unknown tags. This is how ord-dogecoin and wonky-dogeord read the same pairs (they
keep only tag 11), so reading parents never changes which inscriptions exist.

### 1.3 Inscription id field

ord's form: the txid's 32 bytes in **internal byte order** (the displayed hex reversed), then the
index as little-endian bytes with trailing zero bytes trimmed.

- `…i0` is exactly 32 bytes.
- A value shorter than 32 or longer than 36 bytes is invalid.
- With 1 to 3 index bytes, a last byte of `00` is invalid (not trimmed). A full 4-byte index is
  read as is.

## 2. Proving a parent (normative)

For each new inscription, an indexer:

1. Takes the decoded tag 3 ids, in order (§1.2).
2. Collects every inscription held by **any input** of the reveal transaction, at any offset.
3. Marks a named id **proven** if it is in that set, is not the child itself, and was not already
   proven earlier in the list.
4. Records every other named id as **unproven**.

Then:

- A proven parent lists the child among its children, ordered by inscription number. A child lists
  its proven parents in tag order.
- The proof uses only the reveal's inputs. Where the parent goes afterwards does not matter.
- Provenance is permanent. Later moves, sales or burns of either side change nothing.
- A reorg that removes the reveal removes the links with it.
- A child can be a parent. There is no depth limit.
- An unproven parent MUST NOT be treated as a link, collection membership or authorization of any
  kind.

## 3. Building it (wallets)

### 3.1 Layout

ord-dogecoin inscribes on the first koinu of input 0, so input 0 is the child's envelope and parents
come after it:

```
commit:  inputs  [funding…]
         outputs [0] P2SH lock, 0.001 Ð     the child's postage
                 [1] fee coin F, ≥ 0.01 Ð   pays the reveal's whole fee
                 [2] change

reveal:  inputs  [0] commit:0               the envelope, 0.001 Ð
                 [1…k] parent coins          one per parent
                 [k+1] commit:1              the fee coin F
         outputs [0] child, 0.001 Ð         to the inscriber
                 [1…k] each parent back     the coin's exact value, to the inscriber
```

By first-in, first-out koinu flow, the child lands on output 0 and each parent at offset 0 of its
own output. The fee coin comes last, so the miner's fee comes from it.

Wallets:

- MUST NOT put a parent on input 0's first koinu. ord-dogecoin then makes no new inscription at all.
- MUST NOT let a parent's koinu go to the fee. The parent would end up in the coinbase.
- SHOULD check, before signing, that each parent lands at offset 0 of its own output. The input
  values before it must sum to the output values before its output.
- For a multi-transaction Doginal, MUST put the parent coins in the last transaction, the one that
  completes the envelope.

### 3.2 Size

Each parent adds 35 bytes to the scriptSig: the tag push (1 byte) and a 33-byte push of the id. Each
pair is also two more pushes for the redeem script to drop. Keep each push at or under 520 bytes and
the whole scriptSig at or under 1,650 bytes (Dogecoin Core's standard limit), or nodes will not
relay it.

### 3.3 Fees (Dogecoin Core's rule)

For **each** transaction:

```
required fee = ceil(bytes × 0.01 Ð/kB)  +  0.01 Ð × (spendable outputs under 0.01 Ð)
```

Never create an output under 0.001 Ð. It is non-standard and never relays.

- **Commit.** The 0.001 Ð P2SH output owes **+0.01 Ð**. The fee coin is at least 0.01 Ð, so it adds
  nothing.
- **Reveal.** The 0.001 Ð child plus a 0.001 Ð parent owe **+0.02 Ð**, and each further small
  parent owes another 0.01 Ð. All of it comes out of F.

Smallest case: a ~257-byte commit needs at least **0.01257 Ð**. A reveal of B bytes with one
0.001 Ð parent needs `ceil(B × 0.01 Ð/kB) + 0.02 Ð`. The mainnet example's first attempt missed the
commit's +0.01 Ð, and every Core node refused it.

### 3.4 Many children

The proof has no cap on children: a parent can have as many as its holder makes. Making a lot of
them is slower on Dogecoin than on Bitcoin, for three reasons.

- **One child per reveal.** On Bitcoin, ord puts many children in one reveal (`i0`, `i1`, …).
  ord-dogecoin numbers one inscription per transaction, so each child needs its own reveal (§7).
- **The reveals form a chain.** Each child's reveal spends the parent and hands it back in a new
  output, and the next child's reveal spends that output. Children are made one after another,
  never side by side.
- **Core holds at most 25 linked unconfirmed transactions** (`-limitancestorcount` and
  `-limitdescendantcount`, default 25 each; 101 kB of them). A reveal whose commit is still
  unconfirmed counts two (its commit and itself), so a chain of fresh commit/reveal pairs stops at
  about 12 children per block. With every commit confirmed first, the chain takes 25 reveals per
  block. At one block a minute that is about 1,500 children an hour at best, and 10,000 children
  take about 7 hours.

Wallets and tools that make many children:

- SHOULD make all the commits first, ideally in one transaction with one P2SH output (and one fee
  coin) per child, and wait for it to confirm. A standard transaction can be up to 100 kB, which
  is room for over a thousand children's outputs.
- SHOULD then keep at most 25 reveals unconfirmed at a time, and add the next ones as blocks
  confirm the earlier ones.
- For a multi-transaction child, MAY make every piece before the last at any time and in parallel
  with other children. Only the last piece spends the parent (§3.1), so only last pieces join the
  chain.
- MUST check every transaction against §3.3 before the first broadcast. A refused reveal stops
  every reveal after it, because they spend the parent output it was meant to create.
- SHOULD broadcast through their own node and check that peers took each reveal. Classic Doginals
  are malleable (§4): if a relayer changes a reveal's scriptSig, its txid changes, and the reveals
  already built on top of it spend an output that no longer exists. Rebuild from that point. The
  children already made are not affected.
- MAY use 0.01 Ð instead of 0.001 Ð for the child's postage, and keep the parent coin at 0.01 Ð or
  more. Outputs of 0.01 Ð owe no add-on under §3.3, which saves 0.03 Ð per child (+0.01 Ð on the
  commit, +0.02 Ð on the reveal) and leaves 0.009 Ð more in each child's coin. The first reveal can
  top the parent coin up: an output may be larger than the parent's input, and the parent stays at
  offset 0 as long as the outputs before it match the inputs before it.

The parent's holder signs every reveal. A buyer cannot make a child of someone else's parent
without that holder's signature, which is the point of the proof. A public mint therefore either
has the creator make the children first and then sell them, or keeps the parent's key online for
the mint. An online parent key is a risk: **whoever holds the parent can add children for ever**,
and a stolen parent lets the thief add children that look just as real. When a collection is
finished, its creator MAY close it by sending the parent to an OP_RETURN output (burned). Nobody
can spend it after that, so nobody can add a child.

A gallery (tag 17) needs no spend, so galleries can be made in parallel. A one-transaction gallery
holds about 35 ids, because of the 1,650-byte scriptSig limit (§3.2). Brotli compression and
multi-transaction bodies hold more. A gallery is a curator's list, not a proof.

## 4. Security

- **A parent cannot be faked.** A proof needs the parent's coin spent in the reveal, and spending it
  needs its owner's signature. Naming someone else's inscription gives only an unproven claim.
- **Malleability (inherited from classic Doginals).** The redeem script `<pubkey> OP_CHECKSIGVERIFY
  OP_DROP×n OP_1` fixes how many pushes there are, not what they contain. Signatures do not cover
  the scriptSig either. Before confirmation, a relayer or miner could therefore change any push,
  including the body, and that changes the txid and with it the inscription id. For parents, the
  worst case is that a relayer garbles a tag so the child gets no link. A relayer cannot add a
  proven parent: the inputs are fixed by signature, and proof needs a spend. This is not new to
  parents, since bodies have always been exposed the same way.
- **No funds at risk.** Parents go back to the inscriber in the same transaction. The only loss case
  is a wallet sending a parent to the fee, which §3.1 forbids.

## 5. Activation height: 6,500,000

**On mainnet, a reveal transaction mined below block 6,500,000 proves no parent.** Its tag 3 names
are unproven claims at most, and an indexer MAY skip reading them. From block 6,500,000 on, §2
applies. Testnet and regtest apply §2 from genesis.

So an indexer adds parents by reading from block 6,500,000 to tip. It never re-reads Doginals
history from 4,600,000.

### 5.1 Why this height takes nothing away

thedoginalsexplorer.com's indexer re-read the completing script of **every Doginal from block
4,600,000** (ord-dogecoin's first inscription height) to 6,501,495, proving each named parent
against the node, and it has indexed live since. Its public API, `GET /v1/provenance?tab=children`,
reports `backfill.done: true` and **exactly one child in all of history**: `be2ad828…i0`, at block
6,502,665. The same scan found 540 inscriptions using ord metadata and 5 using a metaprotocol, so
trailing fields were in use. Tag 3 with a spend was not.

Blocks below 6,500,000 cannot change, so the activation height and "no height" give the same links
forever. The height only removes the need to read history, and every indexer that applies it agrees
with every other one by construction. You can check the claim with any indexer that implements §1
and §2 over the old range.

### 5.2 Why 6,500,000

- **Lightweight and deterministic.** It is one constant that indexers do not configure, so they
  cannot disagree.
- **Not tied to anyone's transaction.** It is a round number below the first child, not the block
  of the authors' own inscription. "First" stays a fact found by the scan, not something this spec
  declares.
- **Nothing else changes.** Numbering is untouched (§1.2): ord-dogecoin and wonky-dogeord parse these
  fields and ignore them. The proof itself is the same at every height. The height only says where
  indexers start looking.

## 6. Indexer support

| Indexer | Numbers | Parent/child links |
| --- | --- | --- |
| ord-dogecoin, wonky-dogeord (and sites built on them) | unchanged | not read (`Tag::Parent` is declared but unused). Adding it means taking tag 3 from the same field map that already gives tag 11, then applying §2 |
| thedoginalsexplorer.com | unchanged | yes, with a full history pass (§5.1) |
| dogex | unchanged | yes, from 6,500,000 (dogex `104806e`), one- and multi-transaction Doginals, in both its numbering modes |

## 7. Out of scope

These parts of modern ord don't fit ord-dogecoin's numbering, so this spec leaves them out: the
pointer (tag 2), several inscriptions in one reveal (`i1`, `i2`, …), cursed inscriptions, and
anything that needs witness or taproot data.

## Mainnet example

| | Inscription | Block |
| --- | --- | ---: |
| Parent | [`32b14869…acdc65i0`](https://thedoginalsexplorer.com/inscription/32b14869bf1bd8fd8d7b90669fff93f9ad2e8345203610a9c873c5a829acdc65i0) (#180,335,806) | 6,502,039 |
| Child | [`be2ad828…220559i0`](https://thedoginalsexplorer.com/inscription/be2ad828685d5d43b47674513f02636226f5bb3be76f03cce77bea4857220559i0) (#180,337,492) | 6,502,665 |
| Gallery | [`d5bdf227…7096eei0`](https://thedoginalsexplorer.com/inscription/d5bdf22754558ec29d96f3d4a5b2a6475f66a3d3704400f2dfc078fa617096eei0) (#180,337,535), names both (tag 17) | 6,502,675 |

The child's reveal `be2ad828…` spends the parent. The parent now sits at
`be2ad828…220559:1:0`, back at offset 0 of output 1 as in §3.1. The child's tag 3 value is
`65dcac29a8c573c8a910362045832eadf993ff9f66907b8dfdd81bbf6948b132`.

## Author

Jon Heaven: GitHub [@jonheaven](https://github.com/jonheaven) · X [@jontype](https://x.com/jontype).
Review and issues welcome. If you implement this, open a PR to add your indexer to §6.
