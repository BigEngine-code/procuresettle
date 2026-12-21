# ProcureSettle contract API reference

This page documents every public entry point exposed by `PoSettlement` in
[`contracts/po-settlement/src/lib.rs`](../contracts/po-settlement/src/lib.rs).
Signatures, authorization requirements, emitted events, and error sets are
grounded directly in that source file.

Related references:

- [Error reference](ERRORS.md)
- [Events specification](EVENTS.md)
- [Data model specification](DATA-MODEL.md)
- [State machine reference](STATE-MACHINE.md)
- [Authorization patterns](AUTH-PATTERNS.md)
- [Storage TTL and renewal](STORAGE-TTL.md)

## Conventions

- `env: Env` is the Soroban contract environment and is not passed as a client
  argument.
- All entry points return `Result<T, PoError>`. `PoError` is defined in
  `contracts/po-settlement/src/lib.rs`; see [ERRORS.md](ERRORS.md) for causes and
  caller actions.
- Every entry point calls `extend_contract_ttl(&env)`, which renews the contract
  instance and executable TTL only. State-changing paths also renew the relevant
  persistent PO, line, receipt, and receipt-line entries. Read-only preflights
  should be executed through the simulation path so TTL renewal is not committed.
- Authorization failures and token contract failures are Soroban host traps, not
  `PoError` values.
- Monetary values are signed `i128` token base units. Quantities are `u64`.
- Events use the positional schemas in [EVENTS.md](EVENTS.md).

## State-changing entry points

### `create_po`

```rust
pub fn create_po(
    env: Env,
    po_id: u64,
    buyer: Address,
    supplier: Address,
    token: Address,
    lines: Vec<LineInput>,
) -> Result<(), PoError>
```

- **Authorization:** `buyer.require_auth()`.
- **Returns:** `()` on success.
- **Emits:** `po_created` with topics `("po_created", po_id)` and data
  `(buyer, supplier, total_value)`.
- **Possible `PoError` codes:** `InvalidPoId`, `InvalidParties`,
  `AlreadyExists`, `InvalidLine`, `TooManyLines`, `DuplicateLineId`,
  `ArithmeticOverflow`.

Validates all line inputs and the derived total before writing any state, then
stores the PO header in `Draft` status and each `PoLine` with
`accepted_quantity = 0`.

### `accept_po`

```rust
pub fn accept_po(env: Env, po_id: u64) -> Result<(), PoError>
```

- **Authorization:** recorded `supplier.require_auth()`.
- **Returns:** `()` on success.
- **Emits:** none. The `po_accepted` schema in [EVENTS.md](EVENTS.md) is
  reserved and not emitted by the current contract.
- **Possible `PoError` codes:** `NotFound`, `InvalidState`, `InvalidLine`.

Requires the PO to be in `Draft` status and transitions it to `Accepted`.

### `fund_po`

```rust
pub fn fund_po(env: Env, po_id: u64) -> Result<(), PoError>
```

- **Authorization:** recorded `buyer.require_auth()`.
- **Returns:** `()` on success.
- **Emits:** `po_funded` with topics `("po_funded", po_id)` and data
  `(buyer, total_value)`.
- **Possible `PoError` codes:** `NotFound`, `InvalidState`, `InvalidLine`.
- **Host traps:** the token transfer may trap on insufficient balance or
  allowance.

Requires an `Accepted` PO with `funded_value == 0`. Transfers `total_value` of
the stored token from the buyer to the contract, then sets `funded_value` and
transitions the PO to `Funded`.

### `submit_receipt`

```rust
pub fn submit_receipt(
    env: Env,
    po_id: u64,
    receipt_id: u64,
    quantities: Vec<ReceiptQuantityInput>,
) -> Result<(), PoError>
```

- **Authorization:** recorded `supplier.require_auth()`.
- **Returns:** `()` on success.
- **Emits:** `receipt_submitted` with topics
  `("receipt_submitted", po_id, receipt_id)` and data `supplier`.
- **Possible `PoError` codes:** `NotFound`, `InvalidState`, `InvalidReceipt`,
  `ReceiptAlreadyExists`, `UnknownPoLine`, `QuantityExceedsRemaining`,
  `DuplicateReceiptLine`, `InvalidLine`.

Requires the PO to be in `Funded` status. Validates every delta against the
line's current remaining quantity and rejects duplicate line IDs before writing
the receipt header in `Submitted` status and its `ReceiptLine` entries.

### `reject_receipt`

```rust
pub fn reject_receipt(env: Env, po_id: u64, receipt_id: u64) -> Result<(), PoError>
```

- **Authorization:** `buyer.require_auth()` from the PO header.
- **Returns:** `()` on success.
- **Emits:** `receipt_rejected` with topics
  `("receipt_rejected", po_id, receipt_id)` and data `buyer`.
- **Possible `PoError` codes:** `ReceiptNotFound`, `InvalidReceiptState`,
  `NotFound`, `InvalidLine`, `InvalidReceipt`.

Requires a `Submitted` receipt and transitions it to `Rejected`. The receipt ID
remains consumed for the PO.

### `accept_receipt_and_settle`

```rust
pub fn accept_receipt_and_settle(
    env: Env,
    po_id: u64,
    receipt_id: u64,
) -> Result<i128, PoError>
```

- **Authorization:** `buyer.require_auth()` from the PO header.
- **Returns:** the settled value as `i128` token base units.
- **Emits:** `receipt_settled` with topics
  `("receipt_settled", po_id, receipt_id)` and data `settlement_value`; when
  every ordered quantity is accepted, also emits `po_closed` with topics
  `("po_closed", po_id)` and data `(buyer, supplier, paid_value)`.
- **Possible `PoError` codes:** `NotFound`, `InvalidState`, `ReceiptNotFound`,
  `InvalidReceiptState`, `InvalidReceipt`, `UnknownPoLine`,
  `QuantityExceedsRemaining`, `ArithmeticOverflow`,
  `SettlementExceedsFunded`, `InvalidLine`.
- **Host traps:** the token transfer may trap.

Requires a `Funded` PO with `funded_value == total_value` and a `Submitted`
receipt. Recomputes the payout from live accepted quantities, advances each
line's `accepted_quantity`, updates `paid_value`, closes the PO when all ordered
quantities are accepted, marks the receipt `Settled`, and transfers the exact
settlement to the supplier.

### `cancel_po`

```rust
pub fn cancel_po(env: Env, po_id: u64) -> Result<(), PoError>
```

- **Authorization:** both recorded `buyer.require_auth()` and
  `supplier.require_auth()`.
- **Returns:** `()` on success.
- **Emits:** `po_refunded` with topics `("po_refunded", po_id)` and data
  `(buyer, refund)` only when a funded PO produces a positive refund. The
  `po_cancelled` schema in [EVENTS.md](EVENTS.md) is reserved and not emitted by
  the current contract.
- **Possible `PoError` codes:** `NotFound`, `InvalidState`,
  `ArithmeticOverflow`, `InvalidLine`.
- **Host traps:** the token transfer may trap.

Requires the PO to be `Accepted` or `Funded` and transitions it to `Cancelled`.
An `Accepted` PO is cancelled with no transfer and all accounting fields must be
zero. A `Funded` PO must satisfy its funding and payment invariants, must have a
positive remaining balance, and refunds
`funded_value - paid_value - refunded_value` to the buyer while recording it in
`refunded_value`.

## Read-only entry points

All read-only entry points require no authorization, emit no events, and return
`PoError` values only from reading missing or invalid state. They do not write
PO, line, receipt, or receipt-line entries.

### `receipt_value`

```rust
pub fn receipt_value(env: Env, po_id: u64, receipt_id: u64) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** exact token payout as `i128` base units.
- **Possible `PoError` codes:** `ReceiptNotFound`, `InvalidReceiptState`,
  `InvalidReceipt`, `UnknownPoLine`, `QuantityExceedsRemaining`,
  `ArithmeticOverflow`.

Valuates a `Submitted` receipt from stored `quantity_delta` values and current
PO `unit_price` values, rechecking each delta against the line's remaining
quantity. A `Settled` receipt is revalued from its immutable deltas without the
remaining-quantity check. A `Rejected` receipt returns `InvalidReceiptState`.

### `get_receipt`

```rust
pub fn get_receipt(
    env: Env,
    po_id: u64,
    receipt_id: u64,
) -> Result<Receipt, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `Receipt` header.
- **Possible `PoError` codes:** `ReceiptNotFound`.

### `get_receipt_status`

```rust
pub fn get_receipt_status(
    env: Env,
    po_id: u64,
    receipt_id: u64,
) -> Result<ReceiptStatus, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `ReceiptStatus` of the stored receipt.
- **Possible `PoError` codes:** `ReceiptNotFound`.

### `get_receipt_line_ids`

```rust
pub fn get_receipt_line_ids(
    env: Env,
    po_id: u64,
    receipt_id: u64,
) -> Result<Vec<u32>, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** bounded `Vec<u32>` of line IDs recorded on the receipt.
- **Possible `PoError` codes:** `ReceiptNotFound`.

### `get_receipt_line_count`

```rust
pub fn get_receipt_line_count(
    env: Env,
    po_id: u64,
    receipt_id: u64,
) -> Result<u32, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** number of line deltas recorded on the receipt.
- **Possible `PoError` codes:** `ReceiptNotFound`.

### `get_receipt_line`

```rust
pub fn get_receipt_line(
    env: Env,
    po_id: u64,
    receipt_id: u64,
    line_id: u32,
) -> Result<ReceiptLine, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `ReceiptLine` delta for the given line ID.
- **Possible `PoError` codes:** `ReceiptNotFound`.

### `get_po`

```rust
pub fn get_po(env: Env, po_id: u64) -> Result<PurchaseOrder, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `PurchaseOrder` header.
- **Possible `PoError` codes:** `NotFound`.

### `is_po_draft`

```rust
pub fn is_po_draft(env: Env, po_id: u64) -> Result<bool, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `true` when the PO is in `Draft` status.
- **Possible `PoError` codes:** `NotFound`.

### `is_po_accepted`

```rust
pub fn is_po_accepted(env: Env, po_id: u64) -> Result<bool, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `true` when the PO is in `Accepted` status.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_total_value`

```rust
pub fn get_po_total_value(env: Env, po_id: u64) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `total_value` in token base units.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_line_count`

```rust
pub fn get_po_line_count(env: Env, po_id: u64) -> Result<u32, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** number of lines recorded on the PO.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_buyer`

```rust
pub fn get_po_buyer(env: Env, po_id: u64) -> Result<Address, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** buyer address recorded on the PO.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_supplier`

```rust
pub fn get_po_supplier(env: Env, po_id: u64) -> Result<Address, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** supplier address recorded on the PO.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_token`

```rust
pub fn get_po_token(env: Env, po_id: u64) -> Result<Address, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** settlement token address recorded on the PO.
- **Possible `PoError` codes:** `NotFound`.

### `get_funded_value`

```rust
pub fn get_funded_value(env: Env, po_id: u64) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `funded_value` in token base units.
- **Possible `PoError` codes:** `NotFound`.

### `get_po_paid_value`

```rust
pub fn get_po_paid_value(env: Env, po_id: u64) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** cumulative `paid_value` in token base units.
- **Possible `PoError` codes:** `NotFound`.

### `get_line_accepted_quantity`

```rust
pub fn get_line_accepted_quantity(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<u64, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** cumulative `accepted_quantity` for the line.
- **Possible `PoError` codes:** `NotFound`.

### `get_line_accepted_value`

```rust
pub fn get_line_accepted_value(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `accepted_quantity * unit_price` as `i128` token base units.
- **Possible `PoError` codes:** `NotFound`, `ArithmeticOverflow`.

### `get_po_refunded_value`

```rust
pub fn get_po_refunded_value(env: Env, po_id: u64) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** cumulative `refunded_value` in token base units.
- **Possible `PoError` codes:** `NotFound`.

### `get_line`

```rust
pub fn get_line(env: Env, po_id: u64, line_id: u32) -> Result<PoLine, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** stored `PoLine`, including `accepted_quantity`.
- **Possible `PoError` codes:** `NotFound`.

### `get_remaining_line_quantity`

```rust
pub fn get_remaining_line_quantity(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<u64, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `ordered_quantity - accepted_quantity`.
- **Possible `PoError` codes:** `NotFound`, `ArithmeticOverflow`.

### `get_line_unit_price`

```rust
pub fn get_line_unit_price(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** immutable `unit_price` for the line.
- **Possible `PoError` codes:** `NotFound`.

### `is_line_fulfilled`

```rust
pub fn is_line_fulfilled(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<bool, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `true` when `accepted_quantity == ordered_quantity`.
- **Possible `PoError` codes:** `NotFound`.

### `get_line_total_value`

```rust
pub fn get_line_total_value(
    env: Env,
    po_id: u64,
    line_id: u32,
) -> Result<i128, PoError>
```

- **Authorization:** none (read-only).
- **Returns:** `ordered_quantity * unit_price` as `i128` token base units.
- **Possible `PoError` codes:** `NotFound`, `ArithmeticOverflow`.
