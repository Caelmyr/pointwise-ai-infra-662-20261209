from dataclasses import dataclass
from fractions import Fraction
import json

from ..measurement.contracts import CONDITIONS
from ..partition.contracts import GROUPS


class Damaged(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Record:
    fingerprint: str
    state: dict

    @classmethod
    def from_row(cls,row):
        key, body = row
        try:
            state = json.loads(body)
            measurements = state['measurements']
            folds = state['folds']
            if not isinstance(key,str) or not key or set(folds)!=set(GROUPS):
                raise Damaged('invalid archive form')
            if type(state['retired']) is not list or type(state['verified']) is not dict:
                raise Damaged('invalid assay state')
            if type(measurements) is not dict or any(type(fold) is not list for fold in folds.values()):
                raise Damaged('invalid specimen data')
            if any(coupon not in measurements for members in folds.values() for coupon in members):
                raise Damaged('unknown coupon in archive')
            for observed in measurements.values():
                check_measurements(observed)
            if state['pinned'] not in measurements or type(state['paired']) is not list:
                raise Damaged('missing archive requirements')
            if any(member not in measurements for member in state['retired']):
                raise Damaged('unknown retired coupon')
            if 'status' in state and state['status'] not in ('assigned','held'):
                raise Damaged('invalid stored partition status')
            if 'option_count' in state and (type(state['option_count']) is not int or state['option_count']<0):
                raise Damaged('invalid stored layout count')
            if 'hold' in state and state['hold'] is not None and not isinstance(state['hold'],list):
                raise Damaged('invalid stored hold record')
            if state.get('preferred_reference') is not None and state['preferred_reference'] not in measurements:
                raise Damaged('unknown stored preferred coupon')
            if set(state['verified'])-set(GROUPS):
                raise Damaged('unknown issued group')
            for stored in state['verified'].values():
                if not stored['verified'] or set(stored['condition_report'])!=set(CONDITIONS):
                    raise Damaged('invalid stored assay report')
                for condition in stored['condition_report'].values():
                    if type(condition['specimens']) is not list or type(condition['physical_count']) is not int:
                        raise Damaged('invalid stored assay counts')
                    if not condition['specimens'] or condition['physical_count']!=len(condition['specimens']):
                        raise Damaged('invalid stored assay witnesses')
                    if any(specimen not in measurements for specimen in condition['specimens']):
                        raise Damaged('unregistered specimen in stored assay')
                    Fraction(condition['mean'])
        except (TypeError,ValueError,KeyError,ZeroDivisionError,RecursionError) as error:
            raise Damaged('archived campaign is invalid') from error
        return cls(key,state)


def check_measurements(observed):
    if type(observed) is not dict or not observed or observed.keys()-set(CONDITIONS):
        raise Damaged('invalid conditions')
    for result in observed.values():
        if type(result['within_limit']) is not bool or type(result['readings']) is not int or result['readings']<=0:
            raise Damaged('invalid stored evidence')
        if not isinstance(result['mean'],str) or not isinstance(result['variance'],str):
            raise Damaged('invalid stored numeric reading')
        Fraction(result['mean'])
        Fraction(result['variance'])
