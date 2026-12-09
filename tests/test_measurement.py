from fractions import Fraction
import unittest

from couponfold.measurement.contracts import Assessed, Coupon, Sample
from couponfold.measurement.profile import Range, condition_summary, totals
from couponfold.measurement.service import Moments, assess, qualify, ready


class TestMeasurement(unittest.TestCase):
    def test_exact_variance_boundary_accepts_equal_measurement(self):
        # TRAP-24
        measured = Assessed(Fraction(1,2),Fraction(3,4),4)
        even = measured.record(Fraction(3,4))
        smaller = measured.record(Fraction(74,100))
        self.assertTrue(even['within_limit'])
        self.assertFalse(smaller['within_limit'])
        self.assertEqual(even['variance'],'3/4')
        self.assertEqual(even['mean'],'1/2')
        self.assertEqual(even['readings'],4)

    def test_equivalent_raw_packets_keep_exact_repetition_evidence(self):
        # TRAP-60
        packets = (Sample(0,3),Sample(2,1))
        divided = (Sample(0,1),Sample(0,1),Sample(0,1),Sample(2,1))
        a = Moments.accumulate(packets,by_count=True)
        b = Moments.accumulate(divided,by_count=True)
        self.assertEqual(a,b)
        self.assertEqual(a.assessed().mean,Fraction(1,2))
        self.assertEqual(a.assessed().variance,Fraction(3,4))
        self.assertEqual(Range.inspect(packets).captured,Range.inspect(divided).captured)
        self.assertEqual(Range.inspect(packets).zeros,3)
        self.assertEqual(Range.inspect(divided).segments,4)

    def test_split_equivalent_repetitions_keep_the_same_variance_eligibility(self):
        # Splitting the same repeated readings across packets must not flip the
        # variance qualification, at either side of the cutoff.
        packets = (Sample(0,3),Sample(2,1),)
        divided = (Sample(0,1),Sample(0,1),Sample(0,1),Sample(2,1))
        for cutoff, eligible in ((Fraction(3,4),True),(Fraction(7,10),False)):
            with self.subTest(cutoff=cutoff):
                one = qualify((Coupon('s',{'p-cold':packets}),),cutoff)['s']['p-cold']
                other = qualify((Coupon('s',{'p-cold':divided}),),cutoff)['s']['p-cold']
                for field in ('mean','variance','readings','within_limit'):
                    self.assertEqual(one[field],other[field])
                self.assertIs(one['within_limit'],eligible)
                self.assertEqual(one['readings'],4)
        # the raw packet distinction is still preserved as provenance
        packed = qualify((Coupon('s',{'p-cold':packets}),),Fraction(1))['s']['p-cold']['source']
        split = qualify((Coupon('s',{'p-cold':divided}),),Fraction(1))['s']['p-cold']['source']
        self.assertEqual(packed['reported_repetitions'],split['reported_repetitions'])
        self.assertNotEqual(packed['packets'],split['packets'])

    def test_centered_exact_variance_at_large_reading(self):
        base = 10**12-10
        observations = (Sample(base,10**9),Sample(base+2,10**9))
        pooled = Moments.accumulate(observations,by_count=True)
        self.assertEqual(pooled.count,2*10**9)
        self.assertEqual(pooled.assessed().mean,base+1)
        self.assertEqual(pooled.assessed().variance,1)
        self.assertEqual(assess(observations).mean,base+1)
        self.assertEqual(assess(observations).variance,1)

    def test_moment_merge_safely_combines_signed_runs(self):
        left = Moments.accumulate((Sample(-1,2),Sample(-4,2)),by_count=True)
        right = Moments.accumulate((Sample(1,3),),by_count=True)
        result = left.merge(right)
        self.assertEqual(result.count,7)
        self.assertEqual(result.total,-7)
        self.assertEqual(result.squares,37)
        self.assertEqual(result.assessed().variance,Fraction(30,7))
        self.assertIsNone(Moments().assessed())

    def test_qualification_retains_quantities_and_condition_identity(self):
        trace = (Sample(4,9),Sample(4,20))
        coupon = Coupon('tile',{'p-hot':trace,'q-hot':(Sample(0,2),Sample(4,2))})
        result = qualify((coupon,),Fraction(0))
        self.assertEqual(ready(result),{'tile':frozenset(('p-hot',))})
        self.assertEqual(totals(result)['tile'],{'observed_conditions':2,'physical_packets':4,'repetitions':33})
        self.assertEqual(condition_summary(result)['q-hot']['qualified'],[])
        self.assertEqual(condition_summary(result)['p-hot']['qualified'],['tile'])

    def test_signed_range_profile_reports_zero_repeats_and_extrema(self):
        samples = (Sample(-42,2),Sample(0,5),Sample(7,9),Sample(0,2))
        result = Range.inspect(samples).record()
        self.assertEqual(result,{'minimum':-42,'maximum':7,'packets':4,'reported_repetitions':18,
                                 'zero_repetitions':7})
        self.assertEqual(qualify((Coupon('negative',{'q-cold':samples}),),Fraction(1))['negative']['q-cold']['source'],result)
