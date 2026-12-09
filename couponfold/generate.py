"""Emit deterministic non-biological materials sample campaigns."""
import argparse
from itertools import cycle, islice
import json
import random
import sys

from .measurement.contracts import CONDITIONS
from .protocol import MAX_TRACES


def tickets(seed, runs, packets):
    rng = random.Random(seed)
    for number in range(runs):
        identity = f'batch-{number:04d}'
        samples = []
        for index in range(8):
            mean = rng.randint(-100,100)
            rows = [[reading,rng.randint(1,1000)] for reading in islice(cycle((mean,mean-1,mean+1)),packets)]
            label = CONDITIONS[index%len(CONDITIONS)]
            samples.append({'id':f'c{index}','traces':{label:rows}})
        yield {'op':'separate','run':identity,'cutoff':'1','pinned':'c0','paired':[], 'coupons':samples}
        yield from ({'op':'verify','run':identity,'fold':fold} for fold in ('reference','validation'))
        yield {'op':'read','run':identity}


def main(argv=None):
    command = argparse.ArgumentParser(description='Generate repeatable ceramic coupon comparisons.')
    command.add_argument('--seed',type=int,default=42)
    command.add_argument('--runs',type=int,default=3)
    command.add_argument('--packets',type=int,default=32)
    args = command.parse_args(argv)
    if not 1<=args.runs<=1000 or not 1<=args.packets<=MAX_TRACES//8:
        command.error('run count or packets per specimen outside legal bounds')
    for message in tickets(args.seed,args.runs,args.packets):
        sys.stdout.write(json.dumps(message,separators=(',',':'))+'\n')


if __name__ == '__main__':
    main()
