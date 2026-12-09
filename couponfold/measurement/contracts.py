from dataclasses import dataclass
from fractions import Fraction

CONDITIONS = ('p-cold','p-hot','q-cold','q-hot')


@dataclass(frozen=True, slots=True)
class Sample:
    reading: int
    multiplicity: int


@dataclass(frozen=True, slots=True)
class Coupon:
    identity: str
    traces: dict[str, tuple[Sample, ...]]


@dataclass(frozen=True, slots=True)
class Assessed:
    mean: Fraction
    variance: Fraction
    used: int

    def record(self, cutoff):
        return {'mean':str(self.mean),'variance':str(self.variance),
                'readings':self.used,'within_limit':self.variance <= cutoff}
