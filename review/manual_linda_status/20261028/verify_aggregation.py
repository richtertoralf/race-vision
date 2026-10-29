"""Reproduce selected documented v3 decisions, without videos or inference."""
import json
from pathlib import Path
from racevision.bib_track import Aggregation, NumberReading

root = Path(__file__).resolve().parent
cases = json.loads((root/'aggregation-cases.json').read_text())['cases']
count = 0
for case in cases:
    tid = case['track_id']
    readings = [NumberReading(tid, r['number'], r['score'], r['media_time'],
        r['known_at'], tid, 0, 'query_person', 'recorded_doctr') for r in case['readings']]
    for expected in case['expected']:
        actual = Aggregation().state(tid, readings, [tuple(row) for row in case['attempts']], expected['known_at'])
        assert (actual.leader, actual.status) == (expected['leader'], expected['status']), (case['run_id'], tid, expected)
        count += 1
print(f'{count} saved leader/status decisions reproduced with unchanged v3.')
