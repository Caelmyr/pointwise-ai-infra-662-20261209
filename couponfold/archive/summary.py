from collections import Counter

from .contracts import Record


def status(rows):
    runs = retired = 0
    verified = Counter()
    capacities = Counter()
    for payload in rows:
        physical = Record.from_row(payload).state
        runs += 1
        retired += len(physical['retired'])
        verified.update(physical['verified'].keys())
        for name,specimens in physical['folds'].items():
            capacities[name] += len(specimens)
    return {'runs':runs,'retired':retired,'assigned':dict(sorted(capacities.items())),
            'verified':dict(sorted(verified.items()))}
