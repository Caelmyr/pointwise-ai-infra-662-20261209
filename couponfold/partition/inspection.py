from collections import Counter

from ..measurement.contracts import CONDITIONS


def describe(assignment, qualified, retired=()):
    removed = set(retired)
    records = {}
    for fold,members in assignment.items():
        counter = Counter(cell for specimen in members if specimen not in removed for cell in qualified.get(specimen,()))
        records[fold] = {cell:counter[cell] for cell in CONDITIONS}
    return records


def misallocated(groups, registered):
    available = set(registered)
    references = Counter(groups['reference'])
    validation = Counter(groups['validation'])
    used = references + validation
    return {'unused':sorted(available-used.keys()),'unexpected':sorted(used.keys()-available),
            'duplicates':sorted(name for name,quantity in used.items() if quantity>1)}


def bonds(groups,pairs):
    reference = set(groups['reference'])
    validation = set(groups['validation'])
    conflicts = []
    for left,right in pairs:
        if (left in reference and right in validation) or (right in reference and left in validation):
            conflicts.append([left,right])
    return conflicts


def qualification(groups, supports, population, pinned, pairs):
    audit = misallocated(groups,population)
    pair_faults = bonds(groups,pairs)
    anchor_correct = pinned in groups['reference']
    deficiencies = []
    for group,conditions in supports.items():
        for condition,support in conditions.items():
            if not support:
                deficiencies.append({'group':group,'condition':condition})
    clean = not any(audit.values()) and not pair_faults and anchor_correct
    return {'allocation':audit,'conflicting_pairs':pair_faults,'pinned_retained':anchor_correct,
            'deficiencies':deficiencies,'eligible':clean and not deficiencies}
