"""Public GitHub REST search, intended for local use only."""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'gtm-data' / 'prospects.csv'
FIELDS = ['name_or_handle', 'channel', 'segment', 'repo_or_url', 'personal_context', 'draft_subject_or_hook', 'contact_email', 'status', 'date_sent', 'touch_count', 'last_milestone', 'notes']
QUERIES = ['polymarket football', 'polymarket soccer', 'kalshi soccer', 'kalshi football', 'dixon-coles football', 'closing line value soccer']

def config():
    result = dict(os.environ)
    path = Path(__file__).with_name('.env.gtm')
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                result[key.strip()] = value.strip().strip('"\'')
    return result

def github(path, token):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'salmo-local-prospector'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    with urlopen(Request('https://api.github.com' + path, headers=headers), timeout=15) as response:
        return json.load(response)

def append_unique(path, candidates):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(path.open(encoding='utf-8', newline=''))) if path.exists() else []
    seen = {r['name_or_handle'].lower() for r in rows}
    added = 0
    for row in candidates:
        key = row['name_or_handle'].lower()
        if key not in seen:
            rows.append(row); seen.add(key); added += 1
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
    return added

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--max-results', type=int, default=15); args = parser.parse_args()
    token = config().get('GITHUB_TOKEN', ''); candidates = []; seen = set()
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=180)
    for query in QUERIES:
        if len(candidates) >= args.max_results: break
        result = github('/search/repositories?q=' + quote(query + ' fork:false archived:false') + '&sort=updated&per_page=30', token)
        for repo in result.get('items', []):
            owner = repo['owner']['login']
            if owner.lower() in seen or repo.get('fork') or repo.get('archived') or not repo.get('size') or dt.datetime.fromisoformat(repo['pushed_at'].replace('Z', '+00:00')) < cutoff: continue
            profile = github('/users/' + quote(owner), token); email = profile.get('email') or ''
            candidates.append(dict(zip(FIELDS, [owner, 'email' if email else 'github_or_x_dm', 'prediction_market_builder', repo['html_url'], (repo.get('description') or '')[:300], '', email, 'NEW', '', '0', '', ''])))
            seen.add(owner.lower())
            if len(candidates) >= args.max_results: break
    print('New candidates:', append_unique(DATA, candidates))

if __name__ == '__main__': main()