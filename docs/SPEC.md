# Laboratory interface

One UTF-8 JSON object up to 4 MiB including the newline is consumed per request. Responses include `line` and `ok`; malformed requests do not stop the session. Identifiers are ASCII letters or digits and may contain dots, underscores and dashes. The maximum identifier length is 48.

## Test cohorts

`separate` accepts `run`, `coupons`, `cutoff`, `paired`, and `pinned`. A coupon is `{ "id": "s1", "traces": { "p-cold": [[4,3]] } }`. Other conditions are `p-hot`, `q-cold`, and `q-hot`. A coupon may have readings under more than one condition. Each trace is `[reading, repetitions]`, with a signed reading in ±10^12 and a positive repetition count at most 10^9. A run supports 2–14 physical coupons and up to 40,000 combined traces. The cutoff is a nonnegative variance threshold as an integer, finite decimal or a rational string. Eligibility includes equality.

`pinned` identifies a coupon that stays in the reference group. `paired` contains up to 90 pairs of known coupons that must remain together. A `preferred_reference` coupon can break a tie among valid assignments. The two physical groups may have different sizes. Each group must contain a qualified specimen for every crossed condition. Each coupon and all its conditions stay together, and all coupons are either assigned exactly once or the run is held.

## Later operations

| Operation | Fields | Result |
|---|---|---|
| `verify` | `run`, `fold` | Real specimen IDs and the average of qualified per-coupon means at each condition. It stores a report only when all conditions have witnesses. |
| `remove` | `run`, `coupon` | Retires a broken physical coupon and invalidates the affected published assay. Repeating removal preserves the result. |
| `read` | `run` | Saved physical grouping, measurements, retirements, and current verified reports. |
| `audit` | `run` | Assigned specimen counts, live crossed-condition support and comparison of issued assays. |
| `catalog` | `after`, `limit` | Ordered run IDs, with a cursor for the next page. Set limit from 1 to 40. |
| `inventory` | none | Totals for physical records, current verified reports and retirements. |

`--archive` accepts a SQLite filename for independent sessions. The laboratory deliberately preserves original assignment after retirement so a physical rack never changes location in a read-only or recheck operation.
