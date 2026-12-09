from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from couponfold.archive.contracts import Damaged
from couponfold.archive.service import Archive, Conflict
from couponfold.assay.service import remove, verify
from couponfold.measurement.contracts import CONDITIONS


def physical():
    sample = {'mean':'1','variance':'0','within_limit':True,'readings':2,
              'source':{'reported_repetitions':2,'packets':1}}
    return {'folds':{'reference':['r'],'validation':['v']},'pinned':'r','paired':[],
            'measurements':{label:{key:sample for key in CONDITIONS} for label in ('r','v')},
            'retired':[],'verified':{}}


class TestArchive(unittest.TestCase):
    def archive(self,path=None):
        item = Archive(path)
        self.addCleanup(item.close)
        return item

    def test_reopened_archive_preserves_real_removal_and_reports(self):
        # TRAP-57
        with TemporaryDirectory() as temp:
            path = Path(temp)/'lab.sqlite3'
            first = Archive(path)
            stored,replay = first.separate('batch','input',physical)
            self.assertFalse(replay)
            self.assertEqual(stored['folds']['reference'],['r'])
            first.update('batch',lambda state:verify(state,'reference'))
            first.update('batch',lambda state:verify(state,'validation'))
            first.update('batch',lambda state:remove(state,'r'))
            first.close()
            second = Archive(path)
            try:
                result,replay = second.separate('batch','input',lambda: self.fail('already archived'))
                self.assertTrue(replay)
                self.assertEqual(result['retired'],['r'])
                self.assertEqual(set(result['verified']),{'validation'})
                self.assertEqual(second.summary()['verified'],{'validation':1})
            finally:
                second.close()

    def test_failed_transition_is_atomic_and_repeatable(self):
        archive = self.archive()
        archive.separate('campaign','checksum',physical)
        def interrupted(data):
            data['retired'].append('r')
            raise RuntimeError('physical check interrupted')
        with self.assertRaises(RuntimeError):
            archive.update('campaign',interrupted)
        self.assertEqual(archive.read('campaign')['retired'],[])
        self.assertTrue(archive.update('campaign',lambda state:remove(state,'r'))['removed'])
        self.assertEqual(archive.read('campaign')['retired'],['r'])
        self.assertIsNone(archive.update('unknown',interrupted))

    def test_concurrent_removal_records_the_physical_coupon_once(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'archive.sqlite3'
            store = Archive(path)
            store.separate('campaign','checksum',physical)
            waiting = Barrier(2)
            def report_same(_):
                reader = Archive(path)
                try:
                    waiting.wait(timeout=4)
                    return reader.update('campaign',lambda state:remove(state,'r'))
                finally:
                    reader.close()
            try:
                with ThreadPoolExecutor(max_workers=2) as operators:
                    responses = list(operators.map(report_same,(0,1)))
                self.assertEqual(sorted(record['removed'] for record in responses),[False,True])
                self.assertEqual(store.read('campaign')['retired'],['r'])
                self.assertEqual(store.summary()['retired'],1)
            finally:
                store.close()

    def test_overwriting_a_different_run_request_is_invalid(self):
        store = self.archive()
        store.separate('batch','original',physical)
        with self.assertRaises(Conflict):
            store.separate('batch','changed',physical)
        self.assertEqual(store.saved('batch').fingerprint,'original')
        self.assertEqual(store.read('batch')['folds']['validation'],['v'])

    def test_catalog_orders_and_paginates_campaigns(self):
        store = self.archive()
        for identity in ('job-5','job-1','job-3','job-4'):
            store.separate(identity,identity,physical)
        first = store.catalog('',2)
        self.assertEqual(first,{'runs':['job-1','job-3'],'next_after':'job-3'})
        self.assertEqual(store.catalog(first['next_after'],2),{'runs':['job-4','job-5'],'next_after':None})
        self.assertEqual(store.summary()['assigned'],{'reference':4,'validation':4})

    def test_bad_saved_payload_does_not_masquerade_as_unseen_campaign(self):
        store = self.archive()
        store.separate('batch','original',physical)
        store.db.execute("UPDATE campaigns SET document='{}' WHERE run='batch'")
        with self.assertRaises(Damaged):
            store.read('batch')
        self.assertIsNone(store.read('unknown'))

    def test_held_partition_state_round_trips_and_rejects_corrupt_status(self):
        held = physical()
        held['folds'] = {'reference':[],'validation':[]}
        held['status'] = 'held'
        held['option_count'] = 0
        held['hold'] = [{'reason':'no_compliant_layout'}]
        held['preferred_reference'] = None
        store = self.archive()
        store.separate('pending','fp',lambda: held)
        self.assertEqual(store.read('pending')['status'],'held')
        store.db.execute("UPDATE campaigns SET document=json_set(document,'$.status','borrowed') WHERE run='pending'")
        with self.assertRaises(Damaged):
            store.read('pending')
        store.db.execute("UPDATE campaigns SET document=json_set(document,'$.status','held','$.option_count',-1) WHERE run='pending'")
        with self.assertRaises(Damaged):
            store.read('pending')
