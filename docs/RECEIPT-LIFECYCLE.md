# Delivery Receipt Lifecycle (`ReceiptStatus`)

This guide documents the lifecycle of a delivery receipt (`ReceiptStatus`) and
how settlement value (`receipt_value` / `settlement_amount`) and remaining line
quantities are managed in [`contracts/po-settlement/src/lib.rs`](../contracts/po-settlement/src/lib.rs).

## State Diagram

```mermaid
stateDiagram-v2
    [*] --> Submitted : submit_receipt (Supplier)
    Submitted --> Settled : accept_receipt_and_settle (Buyer)
    Submitted --> Rejected : reject_receipt (Buyer)
    Settled --> [*]
    Rejected --> [*]
```

## States

| State | Meaning | Terminal? |
| --- | --- | --- |
| `Submitted` | Supplier has recorded delivered line quantities (`ReceiptLine` entries). Awaiting buyer decision. | No |
| `Settled` | Buyer accepted the receipt; `settlement_amount` was transferred to the supplier and `PoLine.accepted_quantity` was incremented. | Yes |
| `Rejected` | Buyer rejected the receipt; no tokens moved and `PoLine.accepted_quantity` was not modified. | Yes |

## Transitions and Roles

1. **`submit_receipt(po_id, receipt_id, quantities)` (Supplier)**:
   - Requires `header.status == PoStatus::Funded` and `header.supplier.require_auth()`.
   - Requires `receipt_id >= 1`, `1 <= quantities.len() <= header.line_count`, no duplicate `receipt_id` for `po_id`, and no duplicate `line_id` within `quantities`.
   - Each `ReceiptQuantityInput` must have `line_id >= 1`, `quantity_delta >= 1`, and `quantity_delta <= (line.ordered_quantity - line.accepted_quantity)`.
   - Persists `Receipt` with `status = ReceiptStatus::Submitted` and `ReceiptLine` records.
2. **`accept_receipt_and_settle(po_id, receipt_id)` (Buyer)**:
   - Requires `header.status == PoStatus::Funded`, `receipt.status == ReceiptStatus::Submitted`, and `header.buyer.require_auth()`.
   - Computes `settlement_amount`, updates each referenced `PoLine`, transfers tokens from the contract to `header.supplier`, sets `receipt.status = ReceiptStatus::Settled`, and transitions the PO to `PoStatus::Closed` if all lines are now fulfilled.
3. **`reject_receipt(po_id, receipt_id)` (Buyer)**:
   - Requires `header.status == PoStatus::Funded`, `receipt.status == ReceiptStatus::Submitted`, and `header.buyer.require_auth()`.
   - Sets `receipt.status = ReceiptStatus::Rejected` without transferring tokens or modifying `PoLine` quantities.

## How `receipt_value` (`settlement_amount`) Is Calculated

During `accept_receipt_and_settle`, the contract iterates over every `line_id`
recorded in `receipt.line_ids`, loads the corresponding `ReceiptLine` and
`PoLine`, and accumulates the payout using checked arithmetic:

```rust
let line_value = i128::from(receipt_line.quantity_delta)
    .checked_mul(po_line.unit_price)
    .ok_or(PoError::ArithmeticOverflow)?;
settlement_amount = settlement_amount
    .checked_add(line_value)
    .ok_or(PoError::ArithmeticOverflow)?;
```

- Each line's contribution equals `quantity_delta * unit_price`.
- All intermediate multiplications and additions use `checked_mul` and
  `checked_add` (`PoError::ArithmeticOverflow` aborts cleanly with no state
  mutation).
- The contract also verifies `settlement_amount > 0` and
  `header.paid_value + settlement_amount <= header.funded_value` before
  transferring tokens.

## When Remaining Line Quantities Are Decremented

Remaining deliverable quantity for a line is `ordered_quantity - accepted_quantity`
(exposed by `get_remaining_line_quantity(po_id, line_id)`).

- **On `submit_receipt`**: Remaining quantities are **not** decremented. The
  contract validates each `quantity_delta` against the current remaining
  quantity, but `PoLine.accepted_quantity` is unchanged. Multiple `Submitted`
  receipts may coexist until one is settled or rejected.
- **On `reject_receipt`**: Remaining quantities are **not** decremented.
- **On `accept_receipt_and_settle`**: Remaining quantities **are** decremented
  by adding `receipt_line.quantity_delta` to `po_line.accepted_quantity` (with
  `checked_add`, ensuring `accepted_quantity <= ordered_quantity`). If a
  previously submitted receipt now exceeds the updated remaining quantity,
  settling that later receipt will fail with `PoError::QuantityExceedsRemaining`.
