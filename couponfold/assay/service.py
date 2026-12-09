from fractions import Fraction

from ..measurement.contracts import CONDITIONS
from ..partition.contracts import Assignment, GROUPS
from .contracts import Cell, Witness
from .inspection import eligible_publication, laboratory_certificate


def survey(members, data, withdrawn):
    for condition in CONDITIONS:
        readings = []
        for identity in members:
            if identity in withdrawn:
                continue
            observation = data[identity].get(condition)
            if observation is not None and observation['within_limit']:
                readings.append(Witness(identity,Fraction(observation['mean']),observation['readings']))
        yield Cell(condition,tuple(readings))


def verify(state, name):
    assignment = Assignment.load(state['folds'])
    measured = {item.name:item.report() for item in survey(state['folds'][name],state['measurements'],state['retired'])}
    error = eligible_publication(state,assignment)
    checked = laboratory_certificate(name,measured,assignment,error)
    if checked['verified']:
        state['verified'][name] = checked
    else:
        state['verified'].pop(name,None)
    return checked


def remove(state, coupon):
    if coupon not in state['measurements']:
        return {'coupon':coupon,'known':False,'removed':False,'withdrawn':[]}
    if coupon in state['retired']:
        return {'coupon':coupon,'known':True,'removed':False,'withdrawn':[]}
    state['retired'].append(coupon)
    revoked = []
    for name in GROUPS:
        if coupon in state['folds'][name] and state['verified'].pop(name,None) is not None:
            revoked.append(name)
    return {'coupon':coupon,'known':True,'removed':True,'withdrawn':revoked}
