# Purchase Order Lifecycle (`PoStatus`)

This guide explains the lifecycle of a purchase order (`PoStatus`) in
[`contracts/po-settlement/src/lib.rs`](../contracts/po-settlement/src/lib.rs),
covering valid transitions, triggers, caller roles, and preconditions.

## State Diagram

> Note: In the on-chain contract, partial deliveries keep `PoStatus` in
> `Funded` until every line reaches `accepted_quantity == ordered_quantity`,
> at which point the PO transitions to `Closed`.

```mermaid
stateDiagram-v2
    [*] --> Draft : create_po (Buyer)
    Draft --> Accepted : accept_po (Supplier)
    Accepted --> Funded : fund_po (Buyer)
    Accepted --> Cancelled : cancel_po (Buyer + Supplier)
    Funded --> Funded : accept_receipt_and_settle [partial] (Buyer)
    Funded --> Closed : accept_receipt_and_settle [all lines fulfilled] (Buyer)
    Funded --> Cancelled : cancel_po (Buyer + Supplier)
    Closed --> [*]
    Cancelled --> [*]
```

## States

| State | Description |
| --- | --- |
| `Draft` | PO created by the buyer; awaiting supplier acceptance. No escrow funds held. |
| `Accepted` | Terms accepted by the supplier; awaiting full escrow funding from the buyer. |
| `Funded` | Full `total_value` escrowed in the contract. Receipts may be submitted and settled sequentially (partial or full deliveries). |
| `Closed` | Terminal state reached when `accept_receipt_and_settle` fulfills all remaining line quantities (`paid_value == total_value`). |
| `Cancelled` | Terminal state reached via joint `cancel_po` from `Accepted` (no refund) or `Funded` (remaining unpaid escrow refunded to buyer). |

## Transitions, Triggers, Roles, and Conditions

| Transition | Trigger Function | Caller Role (`require_auth`) | Preconditions & Effects |
| --- | --- | --- | --- |
| `(None) -> Draft` | `create_po` | **Buyer** | `po_id >= 1`, `buyer != supplier`, 1–8 lines with `line_id >= 1`, `ordered_quantity >= 1`, `unit_price >= 1`, no duplicate `line_id`. Computes `total_value` with checked arithmetic and stores `PurchaseOrder` + `PoLine` entries. |
| `Draft -> Accepted` | `accept_po` | **Supplier** | PO exists and `status == Draft`. Sets `status = Accepted`. |
| `Accepted -> Funded` | `fund_po` | **Buyer** | PO exists, `status == Accepted`, and `funded_value == 0`. Transfers `total_value` of `token` from buyer to contract; sets `funded_value = total_value` and `status = Funded`. |
| `Funded -> Funded` | `accept_receipt_and_settle` | **Buyer** | Receipt is `Submitted`, line deltas fit remaining quantities, and at least one line still has `accepted_quantity < ordered_quantity` after settlement. Transfers `settlement_amount` to supplier and increments `paid_value`. |
| `Funded -> Closed` | `accept_receipt_and_settle` | **Buyer** | Same as above, and all PO lines now satisfy `accepted_quantity == ordered_quantity` (`paid_value == total_value`). Transfers `settlement_amount` to supplier and marks PO `Closed`. |
| `Accepted -> Cancelled` | `cancel_po` | **Buyer + Supplier** | PO is `Accepted` with `funded_value == 0`, `paid_value == 0`, `refunded_value == 0`. Sets `status = Cancelled` with no token transfer. |
| `Funded -> Cancelled` | `cancel_po` | **Buyer + Supplier** | PO is `Funded`, `funded_value == total_value`, and `funded_value - paid_value > 0`. Transfers remaining unpaid escrow to buyer, sets `refunded_value`, and marks PO `Cancelled`. |

For the complete rejection matrix and error codes, see [STATE-MACHINE.md](STATE-MACHINE.md) and [ERRORS.md](ERRORS.md).
