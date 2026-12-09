import unittest

from couponfold.measurement.contracts import CONDITIONS
from couponfold.partition.contracts import Assignment, Requirements
from couponfold.partition.inspection import bonds, describe, misallocated, qualification
from couponfold.partition.service import audit, coverage, hold_reasons, marginal, options, plan, separate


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

    def test_each_fold_must_cover_all_four_crossed_cells_not_just_marginals(self):
        # Both stations and both temperatures appear, but two crossed cells are absent.
        marginal_only = {name:frozenset(('p-cold','q-hot')) for name in ('a','b','c','d')}
        self.assertTrue(marginal(coverage(('a','b'),marginal_only)))
        held = plan(marginal_only,Requirements('a',()))
        self.assertEqual(held['status'],'held')
        self.assertEqual(held['folds'],{'reference':[],'validation':[]})
        self.assertEqual(held['option_count'],0)
        reasons = {entry['reason'] for entry in held['hold']}
        self.assertIn('condition_unobserved',reasons)
        self.assertIn('no_compliant_layout',reasons)
        self.assertEqual(separate(marginal_only,Requirements('a',())),Assignment())

    def test_groups_may_have_different_sizes_when_coverage_requires_it(self):
        qualified = {'a':frozenset(CONDITIONS),'b':frozenset(CONDITIONS),
                     'c':frozenset(('p-cold','p-hot')),
                     'd':frozenset(('q-cold','q-hot'))}
        result = plan(qualified,Requirements('a',()))
        self.assertEqual(result['status'],'assigned')
        members = result['folds']['reference']+result['folds']['validation']
        self.assertEqual(sorted(members),['a','b','c','d'])
        self.assertEqual(sorted(map(len,result['folds'].values())),[1,3])
        verdict = audit(result['folds'],qualified,Requirements('a',()))
        self.assertTrue(verdict['eligible'])
        self.assertEqual(verdict['missing_conditions'],
                         {'reference':[],'validation':[]})

    def test_single_witness_cell_cannot_support_two_independent_folds(self):
        qualified = {name:(frozenset(CONDITIONS) if name=='d'
                           else frozenset(('p-hot','q-cold','q-hot')))
                     for name in ('a','b','c','d')}
        held = plan(qualified,Requirements('a',()))
        self.assertEqual(held['status'],'held')
        self.assertEqual(hold_reasons(qualified,Requirements('a',()),0),held['hold'])
        marker = next(entry for entry in held['hold'] if entry['reason']=='single_witness_condition')
        self.assertEqual(marker,{'reason':'single_witness_condition','condition':'p-cold','coupon':'d'})

    def test_preferred_reference_breaks_ties_while_default_stays_canonical(self):
        plain = plan(full(),Requirements('a',()))
        preferred = plan(full(),Requirements('a',(),preferred='b'))
        self.assertEqual(plain['folds']['reference'],['a'])
        self.assertEqual(preferred['folds']['reference'],['a','b'])
        self.assertEqual(preferred['option_count'],plain['option_count'])
        self.assertEqual(plan(full(),Requirements('a',(),preferred='b')),preferred)
        every = options(full(),Requirements('a',(),preferred='b'))
        self.assertTrue(all('a' in layout.reference for layout in every))
        self.assertTrue(all(set(layout.reference).isdisjoint(layout.validation) for layout in every))
        self.assertTrue(all(coverage(layout.reference,full())==set(CONDITIONS)
                            and coverage(layout.validation,full())==set(CONDITIONS) for layout in every))

    def test_pair_bonds_are_kept_in_every_compliant_option(self):
        required = Requirements('a',(('a','d'),))
        for layout in options(full(),required):
            self.assertEqual('a' in layout.reference,'d' in layout.reference)
        chosen = plan(full(),required)
        self.assertEqual(set(chosen['folds']['reference']),{'a','d'})

    def test_requirements_that_block_every_coverable_split_are_reported(self):
        impossible = Requirements('a',(('a','b'),('a','c'),('a','d')))
        held = plan(full(),impossible)
        self.assertEqual(held['status'],'held')
        reason = next(entry for entry in held['hold'] if entry['reason']=='requirements_block_layout')
        self.assertEqual(reason['pinned'],'a')
        self.assertEqual(len(reason['paired']),3)
