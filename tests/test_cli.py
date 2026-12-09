import json
from pathlib import Path
from select import select
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

BASE = Path(__file__).resolve().parents[1]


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
