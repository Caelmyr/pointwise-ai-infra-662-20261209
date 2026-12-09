# Laboratory interface

One UTF-8 JSON object up to 4 MiB including the newline is consumed per request. Responses include `line` and `ok`; malformed requests do not stop the session. Identifiers are ASCII letters or digits and may contain dots, underscores and dashes. The maximum identifier length is 48.

## Test cohorts

`separate` accepts `run`, `coupons`, `cutoff`, `paired`, and `pinned`. A coupon is `{ "id": "s1", "traces": { "p-cold": [[4,3]] } }`. Other conditions are `p-hot`, `q-cold`, and `q-hot`. A coupon may have readings under more than one condition. Each trace is `[reading, repetitions]`, with a signed reading in ±10^12 and a positive repetition count at most 10^9. A run supports 2–14 physical coupons and up to 40,000 combined traces. The cutoff is a nonnegative variance threshold as an integer, finite decimal or a rational string. Eligibility includes equality.

Moments weight every reported repetition, so dividing one repeated reading into several equivalent packets never changes the mean, variance or variance eligibility of a condition; the raw packet count remains visible as provenance. `readings` is the total number of physical repetitions behind the assessment.

`pinned` identifies a coupon that stays in the reference group. `paired` contains up to 90 pairs of known coupons that must remain together. A `preferred_reference` coupon can break a tie among valid assignments. The two physical groups may have different sizes. Each group must contain a qualified specimen for every one of the four crossed station/condition cells (both stations and both temperatures alone are not enough). Each coupon and all its conditions stay together, the two groups are physically disjoint, and all coupons are assigned exactly once. When no layout satisfies every constraint the run is held: the response reports `"status":"held"`, empty folds, `option_count: 0` and explicit `hold` reasons (`condition_unobserved`, `single_witness_condition`, `requirements_block_layout`, `no_fold_covers_all_conditions`). A successful run reports `"status":"assigned"` together with the number of compliant layouts in `option_count`. Layout choice is deterministic: `preferred_reference` first, then the smallest reference fold, then coupon order, so a repeat of the same order replays the same grouping.

## Later operations

| Operation | Fields | Result |
|---|---|---|
| `verify` | `run`, `fold` | Real specimen IDs and the average of qualified per-coupon means at each condition. It stores a report only when all conditions have witnesses and the physical assignment is intact; held or damaged campaigns return `verified:false` and store nothing. |
| `remove` | `run`, `coupon` | Retires a broken physical coupon and invalidates the affected published assay. Repeating removal preserves the result. Surviving folds may be re-verified on their remaining coupons; the other fold remains constrained by its own physical evidence, and the original assignment never moves. |
| `read` | `run` | Saved physical grouping, partition status and hold reasons, measurements, retirements, and current verified reports. |
| `audit` | `run` | Assigned specimen counts, live crossed-condition support and comparison of issued assays. |
| `catalog` | `after`, `limit` | Ordered run IDs, with a cursor for the next page. Set limit from 1 to 40. |
| `inventory` | none | Totals for physical records, current verified reports and retirements. |

`--archive` accepts a SQLite filename for independent sessions. The laboratory deliberately preserves original assignment after retirement so a physical rack never changes location in a read-only or recheck operation.
