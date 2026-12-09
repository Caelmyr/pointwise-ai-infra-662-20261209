from itertools import combinations

from ..measurement.contracts import CONDITIONS
from .contracts import Assignment
from .inspection import describe, qualification


def coverage(members, qualified):
    observed = set()
    for name in members:
        observed.update(qualified[name])
    return observed


def marginal(cells):
    stations = {condition[0] for condition in cells}
    temperatures = {condition.split('-')[1] for condition in cells}
    return len(stations)==2 and len(temperatures)==2


def separate(qualified, requirements):
    batch = tuple(qualified)
    for first in combinations(batch,len(batch)//2):
        chosen = set(first)
        if not requirements.compatible(chosen):
            continue
        second = tuple(coupon for coupon in batch if coupon not in chosen)
        if marginal(coverage(first,qualified)) and marginal(coverage(second,qualified)):
            return Assignment(first,second)
    return Assignment()


def audit(groups, qualified, requirements, retired=()):
    assigned = Assignment.load(groups)
    supports = describe(groups,qualified,retired)
    per_group = {name:[cell for cell in CONDITIONS if not counts[cell]] for name,counts in supports.items()}
    counts = {name:len(members) for name,members in groups.items()}
    return {'complete':assigned.complete(qualified), 'physical_collisions':assigned.overlap(),
            'pairing_consistent':requirements.compatible(set(assigned.reference)), 'missing_conditions':per_group,
            'counts':counts,'live_support':supports,
            **qualification(groups,supports,qualified,requirements.pinned,requirements.paired)}
