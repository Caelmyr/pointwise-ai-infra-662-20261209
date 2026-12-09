from dataclasses import dataclass
from fractions import Fraction

from .contracts import Assessed
from .profile import Range


@dataclass(frozen=True, slots=True)
class Moments:
    count: int = 0
    total: int = 0
    squares: int = 0

    @classmethod
    def accumulate(cls, readings, *, by_count):
        count = total = squares = 0
        for row in readings:
            weight = row.multiplicity if by_count else 1
            count += weight
            total += row.reading*weight
            squares += row.reading*row.reading*weight
        return cls(count,total,squares)

    def merge(self, other):
        return Moments(self.count+other.count,self.total+other.total,self.squares+other.squares)

    def assessed(self):
        if not self.count:
            return None
        mean = Fraction(self.total,self.count)
        variance = Fraction(self.squares*self.count-self.total*self.total,self.count*self.count)
        return Assessed(mean,variance,self.count)


def assess(samples):
    # Weight every physical repetition equally. Splitting the same repeated
    # readings across several packets must not change the moments, otherwise
    # equivalent raw streams could receive different variance eligibility.
    return Moments.accumulate(samples,by_count=True).assessed()


def qualify(coupons, cutoff):
    return {coupon.identity:{condition:{**assess(traces).record(cutoff),'source':Range.inspect(traces).record()}
                             for condition,traces in sorted(coupon.traces.items())} for coupon in coupons}


def ready(qualification):
    return {name:frozenset(condition for condition, result in samples.items() if result['within_limit'])
            for name,samples in qualification.items()}
