import json
from pathlib import Path
from select import select
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

BASE = Path(__file__).resolve().parents[1]
RSS_LIMIT = 64*1024*1024


def encode(*operations):
    return b''.join(json.dumps(item).encode()+b'\n' for item in operations)


def execute(data,*opts):
    done = subprocess.run([sys.executable,'-B','-m','couponfold',*opts],cwd=BASE,input=data,
                          capture_output=True,check=True,timeout=10)
    if done.stderr:
        raise AssertionError(done.stderr.decode())
    return [json.loads(line) for line in done.stdout.splitlines()]


class TestCLI(unittest.TestCase):
    def test_real_assignment_verification_and_retirement_readback(self):
        output = execute((BASE/'sample_data/session.ndjson').read_bytes())
        planned, reference, validation, archived, loss, revised = output
        self.assertEqual(planned['folds'],{'reference':['r1'],'validation':['v1']})
        self.assertTrue(reference['result']['verified'])
        self.assertTrue(validation['result']['verified'])
        self.assertEqual(set(archived['record']['verified']),{'reference','validation'})
        self.assertEqual(loss['result']['withdrawn'],['reference'])
        self.assertEqual(revised['record']['retired'],['r1'])
        self.assertEqual(revised['record']['verified'],{'validation':validation['result']})
        self.assertEqual([item['line'] for item in output],list(range(1,7)))

    def test_persistent_reopen_independently_observes_surviving_report(self):
        with TemporaryDirectory() as temp:
            archive = str(Path(temp)/'lab.sqlite3')
            original = execute((BASE/'sample_data/session.ndjson').read_bytes(),'--archive',archive)
            commands = encode({'op':'read','run':'straight'},{'op':'audit','run':'straight'},{'op':'inventory'})
            recovered = execute(commands,'--archive',archive)
        archived, audit, summary = recovered
        self.assertEqual(archived['record'],original[-1]['record'])
        self.assertFalse(audit['result']['eligible'])
        self.assertEqual(audit['result']['verified_comparison']['verified'],['validation'])
        self.assertEqual(summary['result']['runs'],1)
        self.assertEqual(summary['result']['retired'],1)
        self.assertEqual(summary['result']['verified'],{'validation':1})

    def test_response_available_before_closing_input(self):
        arguments = [sys.executable,'-B','-m','couponfold']
        with subprocess.Popen(arguments,cwd=BASE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as cli:
            try:
                for expected, command in ((1,{'op':'inventory'}),(2,{'op':'catalog','after':'','limit':4})):
                    cli.stdin.write(encode(command))
                    cli.stdin.flush()
                    self.assertTrue(select([cli.stdout],[],[],3)[0])
                    reply=json.loads(cli.stdout.readline())
                    self.assertTrue(reply['ok'])
                    self.assertEqual(reply['line'],expected)
                cli.stdin.close()
                self.assertEqual(cli.wait(timeout=3),0)
                self.assertEqual(cli.stderr.read(),b'')
            finally:
                if cli.poll() is None:
                    cli.kill()

    def test_invalid_utf8_and_unknown_requests_do_not_interrupt_followups(self):
        data = b'\xff\n'+encode({'op':'read','run':'missing'},{'op':'catalog','after':'','limit':3},{'op':'inventory'})
        failure,missing,empty,counts = execute(data)
        self.assertEqual(failure['error'],'invalid_order')
        self.assertFalse(missing['found'])
        self.assertEqual(empty['result'],{'runs':[],'next_after':None})
        self.assertEqual(counts['result'],{'runs':0,'retired':0,'assigned':{},'verified':{}})

    def test_large_history_paginates_after_preserving_verified_results(self):
        sample = [json.loads(row) for row in (BASE/'sample_data/session.ndjson').read_bytes().splitlines()]
        stream = [{**entry,'run':f'r-{row:03d}'} for row in reversed(range(42)) for entry in sample[:3]]
        stream += [{'op':'catalog','after':'','limit':40},{'op':'catalog','after':'r-039','limit':40},{'op':'inventory'}]
        replies = execute(encode(*stream))
        self.assertEqual(len(replies),129)
        self.assertEqual(replies[-3]['result']['next_after'],'r-039')
        self.assertEqual(replies[-2]['result'],{'runs':['r-040','r-041'],'next_after':None})
        self.assertEqual(replies[-1]['result']['verified'],{'reference':42,'validation':42})
        self.assertTrue(all(row['ok'] for row in replies))

    def test_maximum_frame_and_combined_traces_follow_normal_real_flow(self):
        sample = [json.loads(row) for row in (BASE/'sample_data/session.ndjson').read_bytes().splitlines()]
        plan = sample[0]
        for item in plan['coupons']:
            reading = item['traces']['p-cold'][0][0]
            item['traces']['p-cold'] = [[reading,10**9-amount] for amount in range(19997)]
        body = encode(plan)[:-1]
        request = body + b' '*((4*1024*1024)-len(body)-1)+b'\n'+encode(*sample[1:4])
        formed,reference,validation,read = execute(request)
        self.assertEqual(formed['line'],1)
        self.assertTrue(all(row['ok'] for row in (formed,reference,validation,read)))
        self.assertEqual(formed['source_totals']['r1']['physical_packets'],20000)
        self.assertEqual(formed['source_totals']['v1']['physical_packets'],20000)
        self.assertEqual(reference['result']['condition_report']['p-cold']['mean'],'0')
        self.assertEqual(validation['result']['condition_report']['p-cold']['mean'],'2')
        self.assertEqual(set(read['record']['verified']),{'reference','validation'})

    def test_held_campaign_is_explicit_and_durable_across_reopen(self):
        order = {'op':'separate','run':'held','pinned':'a','paired':[],'cutoff':'1',
                 'coupons':[{'id':'a','traces':{'p-cold':[[1,4]],'q-hot':[[1,4]]}},
                            {'id':'b','traces':{'p-cold':[[2,4]],'q-hot':[[2,4]]}}]}
        with TemporaryDirectory() as temp:
            archive = str(Path(temp)/'held.sqlite3')
            first = execute(encode(order),'--archive',archive)[0]
            self.assertEqual(first['status'],'held')
            self.assertEqual(first['folds'],{'reference':[],'validation':[]})
            self.assertEqual(first['option_count'],0)
            self.assertTrue(any(item['reason']=='condition_unobserved' for item in first['hold']))
            replay = execute(encode(order),'--archive',archive)[0]
            self.assertTrue(replay['replay'])
            self.assertEqual(replay['hold'],first['hold'])
            reopened = execute(encode({'op':'read','run':'held'},
                                      {'op':'audit','run':'held'}),'--archive',archive)
            self.assertEqual(reopened[0]['record']['status'],'held')
            self.assertFalse(reopened[1]['result']['eligible'])
            verify = execute(encode({'op':'verify','run':'held','fold':'reference'}),'--archive',archive)[0]
            self.assertTrue(verify['found'])
            self.assertFalse(verify['result']['verified'])

    def test_preferred_reference_changes_saved_layout_deterministically(self):
        coupons = [{'id':name,'traces':{cell:[[1,4]] for cell in
                    ('p-cold','p-hot','q-cold','q-hot')}} for name in ('a','b','c','d')]
        order = {'op':'separate','run':'pref','pinned':'a','paired':[],'cutoff':'1','coupons':coupons}
        plain = execute(encode(order))[0]
        chosen = execute(encode({**order,'preferred_reference':'b'}))[0]
        self.assertEqual(plain['folds']['reference'],['a'])
        self.assertEqual(chosen['folds']['reference'],['a','b'])
        self.assertGreater(chosen['option_count'],1)
        self.assertEqual(execute(encode({**order,'preferred_reference':'b'}))[0]['folds'],
                         chosen['folds'])

    def test_split_packets_keep_eligibility_in_continuous_flow(self):
        base = {'op':'separate','run':'split','pinned':'a','paired':[],'cutoff':'3/4',
                'coupons':[{'id':'a','traces':{'p-cold':[[0,3],[2,1]]}},
                           {'id':'b','traces':{'p-cold':[[5,4]]}}]}
        divided = json.loads(json.dumps(base))
        divided['run'] = 'divided'
        divided['coupons'][0]['traces']['p-cold'] = [[0,1],[0,1],[0,1],[2,1]]
        packed, split = execute(encode(base,divided))
        for run in (packed,split):
            evidence = run['measurements']['a']['p-cold']
            self.assertEqual((evidence['mean'],evidence['variance'],evidence['readings']),
                             ('1/2','3/4',4))
            self.assertTrue(evidence['within_limit'])
        self.assertNotEqual(packed['measurements']['a']['p-cold']['source']['packets'],
                            split['measurements']['a']['p-cold']['source']['packets'])

    def test_maximum_frame_stays_under_memory_limit_and_keeps_line_responses(self):
        coupons = [{'id':f'c{index:02d}',
                    'traces':{'p-cold':[[index-7,10**9] for _ in range(2857)]}} for index in range(14)]
        order = {'op':'separate','run':'heavy','pinned':'c00','paired':[],
                 'cutoff':'1000000000000','coupons':coupons}
        body = json.dumps(order,separators=(',',':'))
        frame = (body+' '*((4*1024*1024)-len(body)-1)+'\n').encode()
        tail = encode(*([{'op':'inventory'}]*25))
        before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        done = subprocess.run([sys.executable,'-B','-m','couponfold'],cwd=BASE,input=frame+tail,
                              capture_output=True,check=True,timeout=120)
        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        self.assertLessEqual(peak*1024,RSS_LIMIT)
        self.assertGreater(peak,before)  # the measurement really ran in a child
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([row['line'] for row in replies],list(range(1,27)))
        self.assertTrue(all(row['ok'] for row in replies))
        self.assertEqual(replies[0]['source_totals']['c00']['physical_packets'],2857)
