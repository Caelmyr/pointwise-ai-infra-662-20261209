import unittest

from couponfold.measurement.contracts import CONDITIONS
from couponfold.partition.contracts import Assignment, Requirements
from couponfold.partition.inspection import bonds, describe, misallocated, qualification
from couponfold.partition.service import audit, coverage, marginal, separate


def full():
    return {name:frozenset(CONDITIONS) for name in ('a','b','c','d')}


class TestPartition(unittest.TestCase):
    def test_two_healthy_groups_preserve_links_and_reference_anchor(self):
        required = Requirements('a',(('a','c'),))
        partition = separate(full(),required)
        self.assertEqual(partition.reference,('a','c'))
        self.assertEqual(partition.validation,('b','d'))
        self.assertTrue(partition.complete(full()))
        verdict = audit(partition.record(),full(),required)
        self.assertTrue(verdict['eligible'])
        self.assertTrue(verdict['pairing_consistent'])
        self.assertEqual(verdict['allocation'],{'unused':[],'unexpected':[],'duplicates':[]})

    def test_assignment_detects_same_specimen_in_two_groups(self):
        # TRAP-58
        participants = Assignment(('a','b'),('b','c'))
        written = participants.record()
        self.assertFalse(participants.complete(full()))
        self.assertEqual(participants.overlap(),['b'])
        self.assertEqual(Assignment.load(written),participants)
        self.assertEqual(misallocated(written,full()),{'unused':['d'],'unexpected':[],'duplicates':['b']})
        self.assertFalse(qualification(written,describe(written,full()),full(),'a',())['eligible'])

    def test_marginals_cannot_prove_crossed_conditions(self):
        sample = {'a':{'p-cold'},'b':{'q-hot'}}
        subset = coverage(('a','b'),sample)
        self.assertEqual(subset,{'p-cold','q-hot'})
        self.assertTrue(marginal(subset))
        self.assertNotEqual(subset,set(CONDITIONS))
        self.assertFalse(marginal(coverage(('a',),sample)))

    def test_retired_material_remains_in_partition_but_no_longer_supports_a_cell(self):
        groups = {'reference':['r'],'validation':['v']}
        data = {'r':set(CONDITIONS),'v':set(CONDITIONS)}
        flags = audit(groups,data,Requirements('r',()),['r'])
        self.assertTrue(flags['complete'])
        self.assertFalse(flags['eligible'])
        self.assertEqual(flags['missing_conditions']['reference'],list(CONDITIONS))
        self.assertEqual(flags['missing_conditions']['validation'],[])
        self.assertEqual(flags['live_support']['reference']['p-hot'],0)
        self.assertEqual(groups['reference'],['r'])

    def test_crossed_pairs_identify_incorrect_custody(self):
        groups = {'reference':['a','b'],'validation':['c','d']}
        broken = bonds(groups,[('a','d'),('d','c'),('b','c')])
        self.assertEqual(broken,[['a','d'],['b','c']])
        result = qualification(groups,describe(groups,full()),full(),'a',(('a','d'),))
        self.assertFalse(result['eligible'])
        self.assertTrue(result['pinned_retained'])
        self.assertEqual(result['conflicting_pairs'],[['a','d']])

    def test_assignment_rejects_same_group_duplicates_even_when_union_is_complete(self):
        bad = Assignment(('a','a','b'),('c','d'))
        self.assertFalse(bad.complete(full()))
        self.assertEqual(bad.overlap(),[])
        self.assertEqual(misallocated(bad.record(),full())['duplicates'],['a'])
        self.assertFalse(Assignment().complete({}))
