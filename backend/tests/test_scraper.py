import unittest
from unittest.mock import patch
from backend.scraper import Source, fetch_pages
from backend.models import Category, PageContent

class TraversalTests(unittest.TestCase):
    def test_budget_origin_and_cycles(self):
        source = Source("test", "Test", "https://example.org/events", Category.MARKT, max_pages=2)
        page = PageContent(source.url, "Events", "", [], [("Mehr", "https://example.org/event/1"), ("Next", "https://other.org/event/2"), ("Weiter", source.url)])
        with patch("backend.scraper.fetch_page", return_value=page) as fetch:
            self.assertEqual(len(list(fetch_pages(source, object()))), 2)
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(fetch.call_args_list[1].args[0].url, "https://example.org/event/1")

    def test_explicit_pagination_follows_multiple_pages_with_budget_and_origin(self):
        source = Source("test", "Test", "https://example.org/list", Category.LARP,
                        max_pages=3, pagination_selector='//a[@rel="next"]/@href')
        first = PageContent(source.url, "", "", [], [], pagination_urls=[
            "https://example.org/list?page=2", "https://other.org/list?page=2"])
        second = PageContent("https://example.org/list?page=2", "", "", [],
                             [("Details", "https://example.org/login")],
                             pagination_urls=[source.url, "https://example.org/list?page=3"])
        third = PageContent("https://example.org/list?page=3", "", "", [], [],
                            pagination_urls=["https://example.org/list?page=4"])
        with patch("backend.scraper.fetch_page", side_effect=[first, second, third]) as fetch:
            self.assertEqual(len(list(fetch_pages(source, object()))), 3)
            self.assertEqual([call.args[0].url for call in fetch.call_args_list], [
                source.url, "https://example.org/list?page=2", "https://example.org/list?page=3"])

    def test_larp_next_page_selector_excludes_search_print_and_previous_links(self):
        from backend.scraper import load_sources, fetch_page
        source = next(s for s in load_sources() if s.slug == "larpkalender")
        raw = '<main><a href="/termine/index.html?start=51">&gt;&gt;</a>' \
              '<a href="/termine/index.html?start=1">&lt;&lt;</a>' \
              '<a href="/termine/index.html?monat=1">Jan</a>' \
              '<a href="/termine/index.html?template=print">Druckansicht</a></main>'
        from types import SimpleNamespace
        from unittest.mock import Mock
        page = fetch_page(source, Mock(fetch=Mock(return_value=SimpleNamespace(text=raw))))
        self.assertEqual(page.pagination_urls,
                         ["https://www.larpkalender.de/termine/index.html?start=51"])
