# CouponFold

CouponFold records intact ceramic test coupons, puts each in an actual reference or validation group, and runs the same four-condition assay against the assigned material. A broken test coupon can be retired without losing unrelated comparisons. A SQLite archive makes the operations durable.

```sh
python3.11 -B -m couponfold < sample_data/session.ndjson
python3.11 -B -m couponfold --archive lab.sqlite3 < sample_data/session.ndjson
python3.11 -B -m unittest discover -s tests
```

Use `python3.11 -B -m couponfold.generate --seed 11 --packets 10` for a repeatable specimen stream. [The protocol](docs/SPEC.md) describes fields and limits. The container uses Python 3.11 with no external dependencies.
