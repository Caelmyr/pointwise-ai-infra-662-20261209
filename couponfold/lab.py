from .assay.inspection import compare_verified
from .assay.service import remove, verify
from .measurement.profile import condition_summary, totals
from .measurement.service import qualify, ready
from .partition.contracts import Requirements
from .partition.service import audit, separate
from .protocol import Order


class Lab:
    def __init__(self,archive):
        self.archive = archive

    def process(self,request):
        run = request.run
        if isinstance(request,Order):
            def prepare():
                measured = qualify(request.coupons,request.cutoff)
                plan = separate(ready(measured),request.requirements)
                return {'folds':plan.record(),'measurements':measured,'verified':{},'retired':[],
                        'pinned':request.requirements.pinned,'paired':list(request.requirements.paired)}
            stored,replay = self.archive.separate(run,request.fingerprint,prepare)
            return {'op':'separate','run':run,'replay':replay,'folds':stored['folds'], 'measurements':stored['measurements'],'source_totals':totals(stored['measurements']),
                    'conditions':condition_summary(stored['measurements'])}
        op = request.op
        if op == 'inventory':
            return {'op':op,'result':self.archive.summary()}
        if op == 'catalog':
            return {'op':op,'result':self.archive.catalog(run,request.argument)}
        response = {'op':op,'run':run}
        if op in ('verify','remove'):
            action = verify if op=='verify' else remove
            result = self.archive.update(run,lambda state: action(state,request.argument))
            return {**response,'found':result is not None,'result':result}
        stored = self.archive.read(run)
        if stored is None:
            return {**response,'found':False}
        if op == 'read':
            return {**response,'found':True,'record':stored}
        constraints = Requirements(stored['pinned'],tuple(tuple(pair) for pair in stored['paired']))
        result = audit(stored['folds'],ready(stored['measurements']),constraints,stored['retired'])
        result['verified_comparison'] = compare_verified(stored)
        return {**response,'found':True,'result':result}
