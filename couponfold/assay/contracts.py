from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Witness:
    coupon: str
    mean: Fraction
    repeats: int

    def record(self):
        return {'coupon':self.coupon,'mean':str(self.mean),'readings':self.repeats}


@dataclass(frozen=True, slots=True)
class Cell:
    name: str
    observations: tuple[Witness, ...]

    def reference_mean(self):
        if not self.observations:
            return None
        result = sum(item.mean for item in self.observations)/len(self.observations)
        return str(result)

    def report(self):
        return {'specimens':[item.coupon for item in self.observations],'mean':self.reference_mean(),
                'physical_count':len(self.observations),'readings':sum(item.repeats for item in self.observations),
                'evidence':[item.record() for item in self.observations]}
