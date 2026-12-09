from fractions import Fraction
from io import BytesIO
import json
import unittest

from couponfold.generate import tickets
from couponfold.protocol import MAX_FRAME, Invalid, frames, parse, threshold


def encode(value):
    return json.dumps(value).encode()+b'\n'


def candidate():
    return {'op':'separate','run':'run','cutoff':'3/4','pinned':'a','paired':[],
            'coupons':[{'id':'a','traces':{'p-hot':[[0,3],[2,1]]}},
                       {'id':'b','traces':{'q-cold':[[-5,3]]}}]}


class TestProtocol(unittest.TestCase):
    def test_parser_preserves_signed_values_and_original_identity(self):
        content = candidate()
        content['preferred_reference'] = 'b'
        order = parse(encode(content))
        self.assertEqual(order.run,'run')
        self.assertEqual(order.cutoff,Fraction(3,4))
        self.assertEqual(order.requirements.pinned,'a')
        self.assertEqual(order.requirements.preferred,'b')
        self.assertEqual(order.coupons[1].traces['q-cold'][0].reading,-5)

    def test_decimal_threshold_and_replay_fingerprint(self):
        self.assertEqual(threshold('0.750000'),Fraction(3,4))
        request = candidate()
        mirror = dict(reversed(list(request.items())))
        self.assertEqual(parse(encode(request)).fingerprint,parse(encode(mirror)).fingerprint)
        for invalid in ('1/0','-1/2','01.0000001','nan',True,-1):
            with self.subTest(value=invalid):
                with self.assertRaises(Invalid):
                    threshold(invalid)

    def test_overflow_is_drained_before_next_valid_request(self):
        source = BytesIO(b'x'*(MAX_FRAME+100)+b'\n'+b'{"op":"inventory"}\n')
        frames_ = list(frames(source))
        self.assertEqual(frames_[0],(1,None))
        self.assertEqual(frames_[1][0],2)
        self.assertEqual(parse(frames_[1][1]).op,'inventory')
        self.assertEqual(next(frames(BytesIO(b' '*MAX_FRAME)))[0],1)

    def test_physical_identifiers_are_unique_and_pair_members_known(self):
        order = candidate()
        order['paired'] = [['a','outside']]
        with self.assertRaises(Invalid):
            parse(encode(order))
        order['paired'] = [['a','a']]
        with self.assertRaises(Invalid):
            parse(encode(order))
        order['paired'] = []
        order['coupons'][1]['id'] = 'a'
        with self.assertRaises(Invalid):
            parse(encode(order))

    def test_repeatable_generator_outputs_all_domains_for_expected_cases(self):
        run = list(tickets(42,2,14))
        self.assertEqual(run,list(tickets(42,2,14)))
        self.assertEqual(len(run),8)
        active = parse(encode(run[0]))
        self.assertEqual(len(active.coupons),8)
        self.assertTrue(all(len(next(iter(c.traces.values())))==14 for c in active.coupons))
        self.assertEqual({name for c in active.coupons for name in c.traces},{'p-cold','p-hot','q-cold','q-hot'})

    def test_stream_rejects_multibyte_encoding_and_duplicate_fields(self):
        for wire in (b'\xff\xff',b'{"op":"inventory","op":"audit"}',b'[]'):
            with self.subTest(wire=wire):
                with self.assertRaises(Invalid):
                    parse(wire)
