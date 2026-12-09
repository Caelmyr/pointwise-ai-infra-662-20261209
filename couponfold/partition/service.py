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


def _splits(batch, requirements, constrained):
    for size in range(1,len(batch)):
        for first in combinations(batch,size):
            chosen = frozenset(first)
            if constrained and not requirements.compatible(chosen):
                continue
            second = tuple(coupon for coupon in batch if coupon not in chosen)
            yield Assignment(first,second)


def _covers_all_cells(members, qualified):
    # Every group needs each crossed station/condition cell, not merely one
    # reading at each station and one at each temperature (the marginals).
    return coverage(members,qualified) >= set(CONDITIONS)


def options(qualified, requirements):
    """Every compliant, physically disjoint layout, in canonical order."""
    batch = tuple(qualified)
    found = []
    for layout in _splits(batch,requirements,constrained=True):
        if _covers_all_cells(layout.reference,qualified) and _covers_all_cells(layout.validation,qualified):
            found.append(layout)
    return found


def _preference_key(layout, preferred):
    if preferred is None:
        return (0,)
    return (0 if preferred in layout.reference else 1,)


def choose_layout(qualified, requirements):
    layouts = options(qualified,requirements)
    if not layouts:
        return None,0
    preferred = requirements.preferred
    chosen = min(layouts,key=lambda layout:
                 _preference_key(layout,preferred)+(len(layout.reference),)+layout.reference+layout.validation)
    return chosen,len(layouts)


def hold_reasons(qualified, requirements, candidate_count):
    reasons = []
    witnesses = {cell:sorted(name for name,cells in qualified.items() if cell in cells) for cell in CONDITIONS}
    for cell,holders in witnesses.items():
        if not holders:
            reasons.append({'reason':'condition_unobserved','condition':cell})
        elif len(holders)==1:
            reasons.append({'reason':'single_witness_condition','condition':cell,'coupon':holders[0]})
    if candidate_count==0:
        if not reasons:
            relaxed = [layout for layout in _splits(tuple(qualified),requirements,constrained=False)
                       if _covers_all_cells(layout.reference,qualified) and _covers_all_cells(layout.validation,qualified)]
            reasons.append({'reason':'requirements_block_layout' if relaxed else 'no_fold_covers_all_conditions',
                            'pinned':requirements.pinned,
                            'paired':[list(pair) for pair in requirements.paired]})
        else:
            reasons.append({'reason':'no_compliant_layout'})
    return reasons


def plan(qualified, requirements):
    chosen,candidate_count = choose_layout(qualified,requirements)
    if chosen is None:
        return {'folds':Assignment().record(),'status':'held','option_count':0,
                'hold':hold_reasons(qualified,requirements,candidate_count)}
    return {'folds':chosen.record(),'status':'assigned','option_count':candidate_count,'hold':None}


def separate(qualified, requirements):
    chosen,_ = choose_layout(qualified,requirements)
    return chosen if chosen is not None else Assignment()


def audit(groups, qualified, requirements, retired=()):
    assigned = Assignment.load(groups)
    supports = describe(groups,qualified,retired)
    per_group = {name:[cell for cell in CONDITIONS if not counts[cell]] for name,counts in supports.items()}
    counts = {name:len(members) for name,members in groups.items()}
    return {'complete':assigned.complete(qualified), 'physical_collisions':assigned.overlap(),
            'pairing_consistent':requirements.compatible(set(assigned.reference)), 'missing_conditions':per_group,
            'counts':counts,'live_support':supports,
            **qualification(groups,supports,qualified,requirements.pinned,requirements.paired)}
