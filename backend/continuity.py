"""Preserve current records on temporary source failures and reuse geocoding."""
import argparse
import json
import math
import time
from pathlib import Path

from .dedupe import deduplicate
from .models import EventDraft


def retain_previous(events, baseline, health, today):
    failed = {r['name'] for r in health.get('sources', [])
              if r.get('errors') or r.get('extracted') == 0}
    # Already accepted organizer entries are part of the static baseline.
    # Keep them until expiry even though the old form service is disabled.
    failed.add('Veranstaltermeldung')
    retained = []
    for row in baseline.get('events', []):
        if row.get('source_name') not in failed:
            continue
        try:
            event = EventDraft.from_dict(row)
            if event.is_valid and event.has_location and event.end_date >= today:
                retained.append(event)
        except (ValueError, KeyError, TypeError):
            continue
    combined, _ = deduplicate([*events, *retained])
    combined.sort(key=lambda e: (e.start_date, e.title))
    return combined, len(combined) - len(events)


def seed_geocode_cache(baseline, cache_path):
    target = Path(cache_path)
    try:
        cache = json.loads(target.read_text(encoding='utf-8'))
        if not isinstance(cache, dict): cache = {}
    except (OSError, ValueError): cache = {}
    added = 0
    for row in baseline.get('events', []):
        precision = row.get('location_precision')
        if precision not in {'city', 'venue'}:
            continue
        try:
            lat, lng = float(row['lat']), float(row['lng'])
            if not (math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180):
                continue
        except (KeyError, TypeError, ValueError): continue
        query = ', '.join(dict.fromkeys(row.get(k, '') for k in ('address','venue','zip','city') if row.get(k)))
        key = ' '.join(query.split()).strip(' ,').lower()
        if not key or key in cache: continue
        cache[key] = {'lat':lat,'lng':lng,'label':query,'source':'city' if precision == 'city' else 'nominatim','cached_at':time.time()}
        added += 1
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(cache,ensure_ascii=False,indent=2),encoding='utf-8')
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',required=True,type=Path)
    parser.add_argument('--seed-cache',required=True,type=Path)
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding='utf-8'))
    if not isinstance(baseline.get('events'),list): raise ValueError('Invalid baseline')
    print(f'Reused {seed_geocode_cache(baseline,args.seed_cache)} previous geocoding results')

if __name__ == '__main__': main()
