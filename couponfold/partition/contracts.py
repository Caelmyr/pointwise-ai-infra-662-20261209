from dataclasses import dataclass

GROUPS = ('reference','validation')


@dataclass(frozen=True, slots=True)
class Requirements:
    pinned: str
    paired: tuple[tuple[str, str], ...]
    preferred: str | None = None

    def compatible(self, group):
        return self.pinned in group and all((first in group)==(second in group) for first,second in self.paired)


@dataclass(frozen=True, slots=True)
class Assignment:
    reference: tuple[str, ...] = ()
    validation: tuple[str, ...] = ()

    def record(self):
        return {'reference':list(self.reference),'validation':list(self.validation)}

    def overlap(self):
        return sorted(set(self.reference)&set(self.validation))

    def complete(self, expected):
        members = self.reference+self.validation
        target = set(expected)
        if not self.reference or not self.validation:
            return False
        complete = len(members)==len(target) and set(members)==target
        return complete and not self.overlap()

    @classmethod
    def load(cls,groups):
        return cls(tuple(groups['reference']),tuple(groups['validation']))
