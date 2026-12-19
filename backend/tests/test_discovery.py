import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lxml import html
from backend.discovery import (canonical_url, ensure_public_url, eligible_events,
                               discover, load_discovered_sources)
from backend.http import FetchError, GuardedRedirectHandler

TODAY = date(2026, 12, 8)


def markup(**changes):
    event = {"@type": "Festival", "name": "Mittelaltermarkt", "startDate": "2027-05-01",
             "endDate": "2027-05-02", "location": {"address": {"addressCountry": "DE",
             "postalCode": "23879", "addressLocality": "Mölln"}}} | changes
    return '<script type="application/ld+json">' + json.dumps(event) + '</script>'


class DiscoveryTests(unittest.TestCase):
    def test_supported_topic_german_location_and_date_are_required(self):
        url = "https://example.org/market"
        self.assertEqual(len(eligible_events(html.fromstring(markup()), url, TODAY)), 1)
        for changes in [{"name": "Weinfest"}, {"endDate": "2027-09-01"},
                        {"startDate": "2026-01-01", "endDate": "2026-01-02"},
                        {"location": {"address": {"addressCountry": "AT", "addressLocality": "Wien"}}},
                        {"eventStatus": "https://schema.org/EventCancelled"},
                        {"location": {"geo": {"latitude": 48.2, "longitude": 14.2}}}]:
            with self.subTest(changes=changes):
                self.assertEqual(eligible_events(html.fromstring(markup(**changes)), url, TODAY), [])

    def test_discovery_follows_organizer_links_and_bounds_work(self):
        pages = {
            "https://calendar.org/": '<a href="https://organizer.org/market">Mittelaltermarkt</a>'
                                     '<a href="https://facebook.com/event/1">Mittelalterfest</a>',
            "https://organizer.org/market": markup(),
        }
        class FakeFetcher:
            def fetch(self, url):
                return SimpleNamespace(text=pages[url], content_type="text/html")
        registry, report = discover([{"region": "Schleswig-Holstein", "url": "https://calendar.org/"}],
                                    FakeFetcher(), [], today=TODAY, max_pages=2)
        self.assertEqual(len(registry["sources"]), 1)
        self.assertEqual(registry["sources"][0]["url"], "https://organizer.org/market")
        self.assertEqual(report["pages_attempted"], 2)
        short, _ = discover([{"url": "https://calendar.org/"}], FakeFetcher(), [], today=TODAY, max_pages=1)
        self.assertEqual(short["sources"], [])

    def test_private_destinations_and_redirects_are_rejected(self):
        with patch("backend.discovery.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 80))]):
            with self.assertRaises(FetchError):
                ensure_public_url("https://example.org/")
            with self.assertRaises(FetchError):
                GuardedRedirectHandler(ensure_public_url).redirect_request(None, None, 302, "", {}, "http://127.0.0.1/")
        self.assertEqual(canonical_url("javascript:alert(1)"), "")
        self.assertEqual(canonical_url("https://user:pass@example.org/"), "")
        self.assertEqual(canonical_url("https://example.org/event?fbclid=1&year=2027#top"), "https://example.org/event?year=2027")

    def test_registry_cannot_disable_topic_gate_or_expand_crawl(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sources.json"
            path.write_text(json.dumps({"sources": [{"url": "https://example.org/market", "validated_at": "now",
                "event_count": 1, "require_topic": False, "max_pages": 1000},
                {"url": "https://other.org/market", "event_count": 1}, "bad"]}), encoding="utf-8")
            source, = load_discovered_sources(path)
            self.assertTrue(source.require_topic)
            self.assertEqual(source.max_pages, 1)

    def test_regions_get_equal_crawl_turns_instead_of_one_region_using_budget(self):
        pages = {
            "https://north.org/": '<a href="/one">Mittelaltermarkt</a><a href="/two">Mittelaltermarkt</a>',
            "https://south.org/": '<a href="/one">Mittelaltermarkt</a>',
            "https://north.org/one": markup(), "https://north.org/two": markup(),
            "https://south.org/one": markup(),
        }
        class FakeFetcher:
            def fetch(self, url):
                return SimpleNamespace(text=pages[url], content_type="text/html")
        registry, report = discover([{"region": "North", "url": "https://north.org/"},
                                    {"region": "South", "url": "https://south.org/"}],
                                    FakeFetcher(), [], today=TODAY, max_pages=4)
        self.assertEqual(report["regions"]["North"]["pages"], 2)
        self.assertEqual(report["regions"]["South"]["pages"], 2)
        self.assertEqual({row["region"] for row in registry["sources"]}, {"North", "South"})

    def test_unvisited_previous_sources_survive_budget_exhaustion(self):
        from datetime import datetime, timezone
        class FakeFetcher:
            def fetch(self, url):
                return SimpleNamespace(text='<main>No events</main>', content_type="text/html")
        old = {"sources": [{"url": "https://existing.org/event", "event_count": 1,
                           "validated_at": datetime.now(timezone.utc).isoformat(), "region": "North"}]}
        registry, _ = discover([{"url": "https://calendar.org/"}], FakeFetcher(), [], old,
                               today=TODAY, max_pages=1)
        self.assertEqual(registry["sources"], old["sources"])
