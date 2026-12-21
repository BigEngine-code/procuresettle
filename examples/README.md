# Sample purchase order and receipts

[`po-sample-3lines.json`](po-sample-3lines.json) orders three lines for PO 1001.
[`receipt-partial.json`](receipt-partial.json) records the first delivery (2001).
[`receipt-full.json`](receipt-full.json) records only the remaining units (2002).
Each payout is the delivered quantity multiplied by the PO unit price.

| Line ID | Ordered | Unit price | Partial qty | Partial payout | Remaining qty | Final payout |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 45000 | 4 | 180000 | 6 | 270000 |
| 2 | 12 | 28000 | 5 | 140000 | 7 | 196000 |
| 3 | 6 | 320000 | 2 | 640000 | 4 | 1280000 |
| **Total** | | | | **960000** | | **1746000** |

Run each calculation from the repository root. The calculator reads each
receipt independently. Together the two payouts settle the full **2706000**.

```sh
python3 scripts/calc-receipt-value.py --po-file examples/po-sample-3lines.json --receipt-file examples/receipt-partial.json
# Total payout: 960000

python3 scripts/calc-receipt-value.py --po-file examples/po-sample-3lines.json --receipt-file examples/receipt-full.json
# Total payout: 1746000
```

See the [examples guide](../docs/EXAMPLES.md) and [CLI walkthrough](../docs/CLI-WALKTHROUGH.md).
