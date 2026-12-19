import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.continuity import retain_previous, seed_geocode_cache
from backend.models import Category, EventDraft

TODAY = date(2026,12,19)
def event(title='Wintermarkt', source='Calendar', end=date(2027,1,1)):
    return EventDraft(title=title,category=Category.MARKT,start_date=date(2026,12,19),end_date=end,source_name=source,source_url='https://example.org/event',city='Berlin',address='Burgweg 1',zip='10115',lat=52.52,lng=13.40,location_precision='venue')

class ContinuityTests(unittest.TestCase):
    def test_retains_future_records_only_for_failed_sources(self):
        old = [event().to_dict(),event('Expired',end=date(2026,12,18)).to_dict(),event('Removed','Healthy').to_dict()]
        kept,n = retain_previous([],{'events':old},{'sources':[{'name':'Calendar','errors':['timeout'],'extracted':0},{'name':'Healthy','errors':[],'extracted':4}]},TODAY)
        self.assertEqual([e.title for e in kept],['Wintermarkt'])
        self.assertEqual(n,1)

    def test_saved_organizer_entry_does_not_require_the_old_api(self):
        old = event(source='Veranstaltermeldung').to_dict()
        kept,n = retain_previous([],{'events':[old]},{'sources':[]},TODAY)
        self.assertEqual(n,1)
        self.assertEqual(kept[0].source_name,'Veranstaltermeldung')

    def test_new_and_old_copy_are_deduplicated(self):
        fresh=event()
        kept,n=retain_previous([fresh],{'events':[fresh.to_dict()]},{'sources':[{'name':'Calendar','errors':['timeout'],'extracted':1}]},TODAY)
        self.assertEqual(len(kept),1)
        self.assertEqual(n,0)

    def test_empty_parser_preserves_future_records(self):
        kept,n=retain_previous([],{'events':[event().to_dict()]},{'sources':[{'name':'Calendar','errors':[],'extracted':0}]},TODAY)
        self.assertEqual(n,1)

    def test_seeding_preserves_existing_cache_and_precision(self):
        with TemporaryDirectory() as directory:
            cache=Path(directory)/'geocode.json'
            cache.write_text(json.dumps({'existing':{'source':'nominatim'}}),encoding='utf-8')
            row=event().to_dict()
            self.assertEqual(seed_geocode_cache({'events':[row]},cache),1)
            data=json.loads(cache.read_text(encoding='utf-8'))
            self.assertEqual(data['burgweg 1, 10115, berlin']['source'],'nominatim')
            self.assertIn('existing',data)
            self.assertEqual(seed_geocode_cache({'events':[row]},cache),0)

    def test_invalid_coordinates_are_not_cached(self):
        with TemporaryDirectory() as directory:
            row=event().to_dict();row['lat']=float('nan')
            self.assertEqual(seed_geocode_cache({'events':[row]},Path(directory)/'geo.json'),0)
