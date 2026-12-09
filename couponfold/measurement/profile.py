from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Range:
    lowest: int
    highest: int
    segments: int
    captured: int
    zeros: int

    @classmethod
    def inspect(cls, samples):
        first = samples[0]
        low = high = first.reading
        segments = captures = zeros = 0
        for sample in samples:
            low = min(low,sample.reading)
            high = max(high,sample.reading)
            segments += 1
            captures += sample.multiplicity
            if sample.reading == 0:
                zeros += sample.multiplicity
        return cls(low,high,segments,captures,zeros)

    def record(self):
        return {'minimum':self.lowest,'maximum':self.highest,'packets':self.segments,
                'reported_repetitions':self.captured,'zero_repetitions':self.zeros}


def totals(measurements):
    return {identity:{'observed_conditions':len(conditions),
                      'physical_packets':sum(item['source']['packets'] for item in conditions.values()),
                      'repetitions':sum(item['source']['reported_repetitions'] for item in conditions.values())}
            for identity,conditions in measurements.items()}


def condition_summary(measurements):
    data = {}
    for identity, results in measurements.items():
        for name, values in results.items():
            entry = data.setdefault(name,{'seen':[],'qualified':[],'reported_repetitions':0})
            entry['seen'].append(identity)
            entry['reported_repetitions'] += values['source']['reported_repetitions']
            if values['within_limit']:
                entry['qualified'].append(identity)
    return {key: data[key] for key in sorted(data)}
