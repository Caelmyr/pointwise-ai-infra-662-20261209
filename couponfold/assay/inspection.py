from fractions import Fraction

from ..measurement.contracts import CONDITIONS
from ..partition.contracts import GROUPS


def compare_verified(state):
    certified = state['verified']
    available = [name for name in GROUPS if name in certified]
    if len(available)!=len(GROUPS):
        return {'comparable':False,'verified':available,'conditions':{}}
    comparisons = {}
    for name in CONDITIONS:
        left = certified['reference']['condition_report'][name]
        right = certified['validation']['condition_report'][name]
        comparisons[name] = compare_cell(left,right)
    return {'comparable':True,'verified':available,'conditions':comparisons}


def compare_cell(left,right):
    first = Fraction(left['mean'])
    second = Fraction(right['mean'])
    return {'reference_mean':str(first),'validation_mean':str(second),
            'validation_minus_reference':str(second-first),
            'reference_count':left['physical_count'],'validation_count':right['physical_count']}


def eligible_publication(state, assignment):
    if not assignment.complete(state['measurements']):
        return 'incomplete_assignment'
    retained = set(assignment.reference)
    if state['pinned'] not in retained:
        return 'missing_reference_coupon'
    if any((a in retained)!=(b in retained) for a,b in state['paired']):
        return 'separated_pair'
    return None


def laboratory_certificate(name, measured, assignment, error):
    missing = [cell for cell,result in measured.items() if not result['specimens']]
    return {'fold':name,'verified':error is None and not missing,'condition_report':measured,
            'missing':missing,'physical_collisions':assignment.overlap(),'allocation_error':error}
