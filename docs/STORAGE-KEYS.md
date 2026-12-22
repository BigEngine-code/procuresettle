# Storage keys and ledger footprint

ProcureSettle stores its business state as Soroban contract data. This page
documents the storage locations used by the contract, the `DataKey` enum that
names each record, the key format for purchase orders, lines, receipts, and
receipt lines, and the lifetime and rent considerations for those entries.

The definitions are in
[`contracts/po-settlement/src/lib.rs`](../contracts/po-settlement/src/lib.rs).
For the data structures themselves, see [`docs/DATA-MODEL.md`](DATA-MODEL.md).
For the complete TTL policy, see [`docs/STORAGE-TTL.md`](STORAGE-TTL.md).

## Storage locations

Soroban gives a contract separate storage namespaces, each with its own
lifetime behavior:

| Location | Used by ProcureSettle | Contents |
| --- | --- | --- |
| Persistent storage | Yes | Every business record under `DataKey`: PO headers, PO lines, receipt headers, and receipt lines. |
| Instance storage | Only for lifetime renewal | The contract instance entry and its Wasm code entry. No `DataKey` business record is stored in instance storage. |
| Temporary storage | No | The contract never calls `env.storage().temporary()`. |

The business records are persistent because they must outlive a single
invocation and must remain recoverable. An expired persistent entry is
**archived** by the network and can be restored with its value intact.
Temporary entries are deleted when their TTL expires and cannot be restored, so
they are unsuitable for purchase orders, receipts, and settlement state.

Instance storage refers to the contract's own instance entry, not to the
`DataKey` records. ProcureSettle calls `env.storage().instance().extend_ttl()`
in `extend_contract_ttl()` at the start of every public entry point. That
renews the contract instance and code lifetime so the contract stays callable;
it does not store or renew individual POs or receipts. Those are renewed
separately in persistent storage.

## `DataKey` enum and key encoding

All persistent records are addressed by one private enum declared in `lib.rs`:

```rust
#[contracttype]
#[derive(Clone)]
enum DataKey {
    Header(u64),
    Line(u64, u32),
    Receipt(u64, u64),
    ReceiptLine(u64, u64, u32),
}
```

The Soroban SDK derives a deterministic `ScVal` encoding from the enum. The
variant name and its exact tuple of arguments form the key, so records with
different variant names or different argument tuples never collide. Each key
belongs to the ProcureSettle contract address that owns the ledger entry; the
contract address is not part of `DataKey`.

### Key formats by record

| Record | Key | Key arguments | Stored value |
| --- | --- | --- | --- |
| Purchase-order header | `DataKey::Header(po_id)` | `po_id: u64` (nonzero) | `PurchaseOrder` |
| Purchase-order line | `DataKey::Line(po_id, line_id)` | `po_id: u64`, `line_id: u32` (nonzero) | `PoLine` |
| Receipt header | `DataKey::Receipt(po_id, receipt_id)` | `po_id: u64`, `receipt_id: u64` (nonzero) | `Receipt` |
| Receipt line | `DataKey::ReceiptLine(po_id, receipt_id, line_id)` | `po_id: u64`, `receipt_id: u64`, `line_id: u32` | `ReceiptLine` |

#### Purchase orders — `DataKey::Header(po_id)`

`create_po` writes one header under `DataKey::Header(po_id)`. The value is a
`PurchaseOrder` containing the buyer, supplier, token address, status,
accounting totals, and the bounded `line_ids` index. `po_id` is caller-supplied
and must be nonzero and unused.

This is the primary entry for lifecycle state. Getters that only need header
fields, such as `get_po`, `get_po_buyer`, and `get_po_total_value`, read this
key. Mutating lifecycle calls also renew the header through `extend_po_ttl()`.

#### Purchase-order lines — `DataKey::Line(po_id, line_id)`

`create_po` writes one `PoLine` for each input line under
`DataKey::Line(po_id, line_id)`. Lines are scoped to their PO, so the same
`line_id` can exist on different POs. A line holds its ordered quantity,
immutable unit price, and cumulative `accepted_quantity`. Settlement updates
`accepted_quantity` in this entry.

Keeping each line in its own entry bounds the serialized size read or written
during a lifecycle call. The header stores only the compact `line_ids` index,
which is capped at `MAX_LINES` (8). `extend_po_ttl()` renews the header and
every line listed in that index.

#### Receipts — `DataKey::Receipt(po_id, receipt_id)`

`submit_receipt` writes one `Receipt` under `DataKey::Receipt(po_id, receipt_id)`.
Receipt IDs are scoped per PO and must be nonzero. The value holds the receipt
ID, PO ID, status (`Submitted`, `Rejected`, or `Settled`), `line_count`, and a
bounded `line_ids` index. Receipt status changes are written back to this same
key; rejected and settled receipts remain stored and their IDs cannot be
reused.

#### Receipt lines — `DataKey::ReceiptLine(po_id, receipt_id, line_id)`

`submit_receipt` writes one `ReceiptLine` for each submitted quantity under
`DataKey::ReceiptLine(po_id, receipt_id, line_id)`. The value contains the line
ID and the asserted `quantity_delta`. Receipt lines are keyed by PO, receipt,
and line, so two receipts for the same PO keep independent deltas. They are
immutable after submission; settlement reads them when calculating a payout.
The receipt's `line_ids` index lists the receipt-line keys to read and renew.

Input-only types (`LineInput` and `ReceiptQuantityInput`) are call arguments,
not stored keys or values. They are converted to `PoLine` and `ReceiptLine`
records before persistence.

## Ledger footprint

A transaction declares the ledger keys it reads and writes in its footprint.
Because ProcureSettle splits records across keys, a call touches only the
records it needs, subject to TTL renewal:

- Header-only reads such as `get_po` need the header entry (plus the contract
  instance/code entries when `extend_contract_ttl()` bumps them).
- `get_receipt` checks that the PO header exists, then reads the receipt entry.
  An unknown PO returns `NotFound` before receipt lookup; a known PO without
  that receipt returns `ReceiptNotFound`.
- `get_line` and the receipt-line getters read their single line entry.
- `submit_receipt` reads the header and referenced PO lines, writes the receipt
  and its receipt-line entries, and renews the header and all PO lines.
- Settlement and rejection read and update the receipt and its lines, update PO
  lines, and renew both the PO records and receipt records.

The bounded line indexes keep the set of keys per PO or receipt limited to at
most eight line entries. Every successful receipt adds its own receipt header
and receipt-line entries; they are not deleted on rejection or settlement. A
PO can have many receipt IDs over its life, so old receipt entries may still
occupy persistent storage and must be renewed or restored if later calls need
them.

## Storage lifetime and rent management

TTL constants in `lib.rs` control renewal:

| Constant | Value | Approximate time at ~5 s per ledger |
| --- | ---: | ---: |
| `TTL_RENEW_THRESHOLD_LEDGERS` | `2_073_601` | 120 days plus one ledger |
| `TTL_RENEW_TO_LEDGERS` | `2_592_000` | 150 days |

The contract uses bump-on-access renewal:

- New persistent entries are extended immediately after they are written, so
  they start at the target TTL rather than the network minimum.
- Successful mutating calls renew the contract instance/code and all related
  persistent records through `extend_po_ttl()` and `extend_receipt_ttl()`.
  These helpers verify that every indexed entry still exists before extending,
  so a PO or receipt is not partially renewed.
- Read-only getters renew only the contract instance/code through
  `extend_contract_ttl()`; they do not extend business records. A PO that is
  only inspected can therefore still archive after long inactivity.
- TTL extensions roll back with the rest of the invocation when a call fails.

The target stays below the network maximum TTL and the threshold sits just
above the network minimum. Both network limits and ledger close time are
configuration parameters, so treat the day values as approximate. Check the
current limits before changing the constants.

### Rent and archived entries

Soroban charges rent through resource fees based on the ledger footprint and
the TTL extension requested. Larger serialized entries and longer TTL
extensions cost more. ProcureSettle manages this by:

- separating records into small persistent entries instead of one large PO
  blob;
- capping line indexes at `MAX_LINES` (8);
- renewing only when an entry is below the threshold, which avoids paying to
  extend on every call;
- renewing business records only on state-changing lifecycle calls, while
  keeping read-only getters cheap.

If an entry is inactive long enough, its TTL reaches zero and it is archived.
Contract code cannot run against an archived entry. Simulate the final
transaction and keep the restore list so archived entries are restored before
execution, or use `RestoreFootprintOp` (`stellar contract restore`) to restore
entries separately. Restored entries return at the network minimum TTL, not at
ProcureSettle's 150-day target; a later successful mutating call can raise
them again.

For a PO that must survive long inactivity, a keeper can submit
`ExtendFootprintTTLOp` (`stellar contract extend`) for the header, all PO lines,
each needed receipt and receipt line, and the instance/code entries if needed.
That operation cannot extend an already archived entry, so restore first. TTL
is a storage-lifecycle policy, not an authorization or business deadline.

See [`docs/STORAGE-TTL.md`](STORAGE-TTL.md) for the full renewal table,
restoration behavior, and operational guidance. The policy is exercised by the
TTL host tests in
[`contracts/po-settlement/src/test.rs`](../contracts/po-settlement/src/test.rs).
