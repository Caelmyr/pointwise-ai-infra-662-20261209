from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import re

from .measurement.contracts import CONDITIONS, Coupon, Sample
from .partition.contracts import GROUPS, Requirements

MAX_FRAME = 4*1024*1024
MAX_TRACES = 40_000
MAX_COUPONS = 14
LABEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z')
NONNEGATIVE = re.compile(r'\d{1,18}(?:/\d{1,18}|\.\d{1,6})?\Z', re.ASCII)


class Invalid(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Order:
    run: str
    coupons: tuple[Coupon, ...]
    cutoff: Fraction
    requirements: Requirements
    fingerprint: str


@dataclass(frozen=True, slots=True)
class Query:
    op: str
    run: str
    argument: str | int | None = None


def identifier(value):
    if type(value) is not str or not LABEL.fullmatch(value):
        raise Invalid('expected a laboratory identifier')
    return value


def number(value,low,high):
    if type(value) is not int or not low<=value<=high:
        raise Invalid(f'expected an integer from {low} to {high}')
    return value


def sequence(value,min_count,max_count=None):
    if max_count is None:
        max_count = min_count
    if not isinstance(value,list) or not min_count<=len(value)<=max_count:
        raise Invalid(f'expected an array containing {min_count} to {max_count} entries')
    return value


def fields(value,required,optional=()):
    if type(value) is not dict or not set(required)<=value.keys() or value.keys()-set(required)-set(optional):
        raise Invalid('missing or unexpected fields')


def threshold(value):
    if type(value) is int:
        return Fraction(number(value,0,10**18))
    if type(value) is not str or not NONNEGATIVE.fullmatch(value):
        raise Invalid('expected a nonnegative rational variance limit')
    try:
        return Fraction(value)
    except ZeroDivisionError as error:
        raise Invalid('illegal variance denominator') from error


def register(rows):
    entries = []
    known = set()
    workload = 0
    for item in sequence(rows,2,MAX_COUPONS):
        fields(item,('id','traces'))
        identity = identifier(item['id'])
        if identity in known:
            raise Invalid('duplicate physical coupon')
        table = item['traces']
        if type(table) is not dict or not table or table.keys()-set(CONDITIONS):
            raise Invalid('unknown or empty specimen condition')
        traces = {}
        for name,raw in table.items():
            values = sequence(raw,1,MAX_TRACES)
            workload += len(values)
            if workload > MAX_TRACES:
                raise Invalid('combined trace count exceeded')
            traces[name] = tuple(Sample(number(reading,-10**12,10**12),number(count,1,10**9))
                                 for reading,count in (sequence(row,2) for row in values))
        entries.append(Coupon(identity,traces))
        known.add(identity)
    return tuple(entries),known


def setup(request,run):
    fields(request,('op','run','coupons','cutoff','paired','pinned'),('preferred_reference',))
    coupons,known = register(request['coupons'])
    pinned = identifier(request['pinned'])
    preferred = identifier(request['preferred_reference']) if 'preferred_reference' in request else None
    if pinned not in known or (preferred is not None and preferred not in known):
        raise Invalid('an unknown coupon cannot be retained by preference')
    paired = []
    for a,b in (sequence(row,2) for row in sequence(request['paired'],0,90)):
        pair = (identifier(a),identifier(b))
        if a==b or a not in known or b not in known:
            raise Invalid('pair links two known different coupons')
        paired.append(pair)
    fingerprint = sha256()
    encoder = json.JSONEncoder(separators=(',',':'),sort_keys=True)
    for piece in encoder.iterencode(request):
        fingerprint.update(piece.encode('utf-8'))
    return Order(run,coupons,threshold(request['cutoff']),Requirements(pinned,tuple(paired),preferred),fingerprint.hexdigest())


def unique(pairs):
    result = dict(pairs)
    if len(result)!=len(pairs):
        raise Invalid('duplicate field name')
    return result


def parse(wire):
    if wire is None:
        raise Invalid('frame exceeds 4 MiB')
    try:
        data = json.loads(wire.decode('utf-8'),object_pairs_hook=unique)
    except (ValueError,RecursionError) as error:
        raise Invalid('expected UTF-8 JSON request') from error
    if type(data) is not dict:
        raise Invalid('expected a request object')
    operation = data.get('op')
    if operation == 'inventory':
        fields(data,('op',))
        return Query(operation,'')
    if operation == 'catalog':
        fields(data,('op','after','limit'))
        after = '' if data['after']=='' else identifier(data['after'])
        return Query(operation,after,number(data['limit'],1,40))
    run = identifier(data.get('run'))
    if operation == 'separate':
        return setup(data,run)
    if operation == 'verify':
        fields(data,('op','run','fold'))
        if data['fold'] not in GROUPS:
            raise Invalid('unknown fold')
        return Query(operation,run,data['fold'])
    if operation == 'remove':
        fields(data,('op','run','coupon'))
        return Query(operation,run,identifier(data['coupon']))
    if operation in ('read','audit'):
        fields(data,('op','run'))
        return Query(operation,run)
    raise Invalid('unknown operation')


def frames(stream):
    index = 0
    while body := stream.readline(MAX_FRAME+1):
        index += 1
        if len(body)<=MAX_FRAME:
            yield index,body
        else:
            while body and not body.endswith(b'\n'):
                body = stream.readline(MAX_FRAME+1)
            yield index,None
