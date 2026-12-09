from fractions import Fraction
import unittest

from couponfold.assay.contracts import Cell, Witness
from couponfold.assay.inspection import compare_cell, compare_verified
from couponfold.assay.service import remove, survey, verify
from couponfold.measurement.contracts import CONDITIONS


def sample(value,readings=4,within=True):
    return {'mean':str(value),'variance':'0','readings':readings,'within_limit':within,
            'source':{'packets':1,'reported_repetitions':readings}}


def setup():
    return {'folds':{'reference':['r1','r2'],'validation':['v']},'pinned':'r1','paired':[],
            'measurements':{'r1':{c:sample(3) for c in CONDITIONS},
                            'r2':{'p-hot':sample(11,100)},'v':{c:sample(8,3) for c in CONDITIONS}},
            'verified':{},'retired':[]}


class TestAssay(unittest.TestCase):
    def test_station_mean_counts_each_physical_test_coupon_once(self):
        measurements = setup()['measurements']
        output = {cell.name:cell.report() for cell in survey(['r1','r2'],measurements,[])}
        inspected=output['p-hot']
        self.assertEqual(inspected['mean'],'7')
        self.assertEqual(inspected['physical_count'],2)
        self.assertEqual(inspected['readings'],104)
        self.assertEqual(inspected['specimens'],['r1','r2'])
        self.assertEqual(output['p-cold']['mean'],'3')

    def test_report_publication_comparison_uses_original_verified_proof(self):
        working = setup()
        self.assertTrue(verify(working,'reference')['verified'])
        self.assertFalse(compare_verified(working)['comparable'])
        self.assertTrue(verify(working,'validation')['verified'])
        report = compare_verified(working)
        self.assertTrue(report['comparable'])
        self.assertEqual(report['conditions']['p-hot']['validation_minus_reference'],'1')
        self.assertEqual(report['conditions']['p-cold']['validation_minus_reference'],'5')
        self.assertEqual(report['verified'],['reference','validation'])

    def test_retirement_revokes_only_affected_report_and_reverify_preserves_other(self):
        working = setup()
        verify(working,'reference')
        verified = verify(working,'validation')
        action = remove(working,'r1')
        self.assertEqual(action['withdrawn'],['reference'])
        self.assertEqual(remove(working,'r1')['withdrawn'],[])
        self.assertFalse(remove(working,'unregistered')['known'])
        self.assertFalse(verify(working,'reference')['verified'])
        self.assertEqual(working['verified'],{'validation':verified})
        self.assertEqual(working['retired'],['r1'])

    def test_contradictory_physical_assignment_cannot_pass_actual_assay(self):
        working = setup()
        working['folds']['validation'].append('r1')
        working['verified']['validation'] = {'verified':True}
        checked = verify(working,'validation')
        self.assertFalse(checked['verified'])
        self.assertEqual(checked['physical_collisions'],['r1'])
        self.assertEqual(checked['allocation_error'],'incomplete_assignment')
        self.assertEqual(checked['missing'],[])
        self.assertEqual(working['verified'],{})

    def test_cross_condition_overcutoff_data_cannot_furnish_eligible_record(self):
        working = setup()
        working['measurements']['v']['q-cold']['within_limit'] = False
        checked = verify(working,'validation')
        self.assertFalse(checked['verified'])
        self.assertEqual(checked['missing'],['q-cold'])
        self.assertIsNone(checked['allocation_error'])
        self.assertEqual(checked['condition_report']['q-cold']['specimens'],[])

    def test_exact_cell_comparison_preserves_fractional_values(self):
        first = Cell('p-hot',(Witness('a',Fraction(1,3),10),Witness('b',Fraction(2,7),1))).report()
        second = Cell('p-hot',(Witness('c',Fraction(1,2),9),)).report()
        result = compare_cell(first,second)
        self.assertEqual(result['reference_mean'],'13/42')
        self.assertEqual(result['validation_minus_reference'],'4/21')
        self.assertEqual(result['reference_count'],2)
        self.assertEqual(result['validation_count'],1)

    def test_split_custody_blocks_publication_even_under_full_coverage(self):
        current = setup()
        current['paired'] = [['r1','v']]
        planned = verify(current,'reference')
        self.assertEqual(planned['missing'],[])
        self.assertFalse(planned['verified'])
        self.assertEqual(planned['allocation_error'],'separated_pair')
        self.assertEqual(current['verified'],{})

    def test_pinned_material_cannot_be_used_on_wrong_side(self):
        current = setup()
        current['pinned'] = 'v'
        plan = verify(current,'validation')
        self.assertFalse(plan['verified'])
        self.assertEqual(plan['allocation_error'],'missing_reference_coupon')
        self.assertEqual(compare_verified(current)['verified'],[])

    def test_loss_of_last_witness_blocks_reverification_while_sibling_fold_holds(self):
        current = setup()
        verify(current,'reference')
        verify(current,'validation')
        # validation's only full-coverage witness is v; retiring it revokes and
        # prevents recertification, while the reference report survives intact.
        action = remove(current,'v')
        self.assertEqual(action['withdrawn'],['validation'])
        checked = verify(current,'validation')
        self.assertFalse(checked['verified'])
        self.assertEqual(checked['missing'],list(CONDITIONS))
        reference = verify(current,'reference')
        self.assertTrue(reference['verified'])
        self.assertEqual(set(current['verified']),{'reference'})
        # the physical custody record itself is never rewritten by retirement
        self.assertEqual(current['folds'],{'reference':['r1','r2'],'validation':['v']})
