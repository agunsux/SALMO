"""Extract fixture inventory from verification datasets.
"""

import json
import glob
import re

paths = [
    'data/verification/REAL_DATA_UI_ACCEPTANCE.json',
    'data/verification/data_integrity_checkpoint.json',
    'data/verification/active_7day_predictions.json',
    'data/verification/audited_cycle_result.json',
    'data/verification/HISTORICAL_ODDS_FORENSIC_AUDIT.json',
    'data/verification/quarantined_mw5_pilot_ledger.jsonl',
    'data/verification/live_prediction_ledger.jsonl'
]

fixtures = {}

for p in paths:
    try:
        with open(p, 'r', encoding='utf-8') as f:
            if p.endswith('.jsonl'):
                for line in f:
                    if line.strip():
                        obj = json.loads(line)
                        prov = obj.get('providerProvenance', {})
                        f_id = prov.get('oddsPapiFixtureId') or obj.get('oddsPapiFixtureId')
                        if f_id and str(f_id).startswith('id1000'):
                            match = obj.get('canonicalMatchId') or obj.get('selection')
                            kickoff = obj.get('predictionTimestamp')
                            fixtures[f_id] = {'match': match, 'kickoff': kickoff, 'source': p}
            else:
                d = json.load(f)
                def extract(obj):
                    if isinstance(obj, dict):
                        f_id = obj.get('oddsPapiFixtureId') or obj.get('fixtureId') or obj.get('oddsEventId')
                        if f_id and isinstance(f_id, str) and f_id.startswith('id1000'):
                            match = obj.get('match') or obj.get('fixture') or f"{obj.get('homeTeam')} vs {obj.get('awayTeam')}"
                            kickoff = obj.get('kickoff') or obj.get('kickoffTime') or obj.get('kickoffUtc') or obj.get('date') or obj.get('startTime')
                            fixtures[f_id] = {'match': match, 'kickoff': kickoff, 'source': p}
                        for v in obj.values():
                            extract(v)
                    elif isinstance(obj, list):
                        for item in obj:
                            extract(item)
                extract(d)
    except Exception as e:
        print(f"Error reading {p}: {e}")

print(f"Total extracted unique fixtures: {len(fixtures)}")
for fid, info in sorted(fixtures.items()):
    print(f"{fid}: {info['match']} | {info['kickoff']} | {info['source']}")
