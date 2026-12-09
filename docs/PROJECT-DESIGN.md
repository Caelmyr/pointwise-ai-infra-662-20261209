# CouponFold engineering design

## 功能模块

| ID | Name | Responsibility | Core | Tests |
|---|---|---|---|---|
| M1 | Measurement | Construct and preserve physical repetition statistics | `couponfold/measurement` | `tests/test_measurement.py` |
| M2 | Partition | Apply whole-coupon paired conditions and independent coverage | `couponfold/partition` | `tests/test_partition.py` |
| M3 | Assay | Read real specimens, verify cross-conditions and withdraw affected reports | `couponfold/assay` | `tests/test_assay.py` |
| M4 | Archive | Save the physical assignment, measurements and subsequent reports atomically | `couponfold/archive` | `tests/test_archive.py` |

## 边界用例

| Case | Condition | Runtime | Test |
| --- | --- | --- | --- |
| TRAP-24 | Exact variance qualification at equality | `couponfold/measurement/service.py` | `tests/test_measurement.py` |
| TRAP-57 | Repeated or concurrent retirement and durable verification | `couponfold/archive/service.py` | `tests/test_archive.py` |
| TRAP-58 | Physical overlap defeats individual condition evidence | `couponfold/partition/service.py` | `tests/test_partition.py` |
| TRAP-60 | Counts and sums preserved across equivalent raw packets | `couponfold/measurement/service.py` | `tests/test_measurement.py` |
| TRAP-61 | Marginals look crossed but a fold misses a station/condition cell | `couponfold/partition/service.py` | `tests/test_partition.py` |
| TRAP-62 | No compliant split: explicit held status with reasons, replayed durably | `couponfold/partition/service.py`, `couponfold/archive` | `tests/test_partition.py`, `tests/test_cli.py` |
| TRAP-63 | Unequal fold sizes and deterministic `preferred_reference` tie-break | `couponfold/partition/service.py` | `tests/test_partition.py`, `tests/test_cli.py` |
