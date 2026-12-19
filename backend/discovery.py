"""Bounded discovery of public event sources from regional calendar links.

No paid API or AI is used. New pages enter collection only after the existing
schema parser finds upcoming, topical events with a German location.
"""
from collections import deque, defaultdict
from datetime import date, datetime, timedelta, timezone
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import socket
import time
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

from lxml import html
from .config import BACKEND_ROOT, Settings
from .health import load_baseline, write_report
from .http import Fetcher, FetchError
from .models import Category
from .parsers import parse_events, walk, clean
from .regional_sources import locate
from .scraper import Source, load_sources
from .topics import relevant_title

BLOCKED_HOSTS = {"facebook.com", "instagram.com", "youtube.com", "youtu.be", "tiktok.com", "x.com", "twitter.com", "pinterest.com"}
SKIP_SUFFIXES = (".pdf", ".jpg", ".jpeg", ".png", ".webp", ".zip", ".svg", ".mp4", ".css", ".js")


def canonical_url(value, base=""):
    try:
        parts = urlsplit(urljoin(base, value))
        host = (parts.hostname or "").lower().removeprefix("www.")
        if (parts.scheme not in ("http", "https") or not host or parts.username or parts.password
                or parts.port not in (None, 80, 443) or "." not in host
                or any(host == blocked or host.endswith("." + blocked) for blocked in BLOCKED_HOSTS)
                or parts.path.lower().endswith(SKIP_SUFFIXES)):
            return ""
        query = urlencode(sorted((key, val) for key, val in parse_qsl(parts.query)
                                 if not key.lower().startswith("utm_") and key.lower() not in ("fbclid", "gclid")))
        return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", query, ""))
    except (ValueError, TypeError):
        return ""


def ensure_public_url(url):
    if not canonical_url(url):
        raise FetchError("Not a public HTML URL")
    host = urlsplit(url).hostname
    try:
        addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as error:
        raise FetchError(f"DNS lookup failed for {host}") from error
    if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
        raise FetchError("Non-public network destination rejected")


def discovered_source(url):
    host = (urlsplit(url).hostname or "").removeprefix("www.")
    slug = "discovered-" + hashlib.sha256(url.encode()).hexdigest()[:14]
    return Source(slug, "Webfund: " + host, url, Category.MARKT, max_pages=1, require_topic=True)


def eligible_events(document, url, today):
    source = discovered_source(url)
    events = parse_events(document, url, source)
    declared_german = set()
    for script in document.xpath('//script[@type="application/ld+json"]/text()'):
        try:
            items = walk(json.loads(script))
            for item in items:
                places = item.get("location", [])
                places = places if isinstance(places, list) else [places]
                for place in places:
                    if not isinstance(place, dict) or not isinstance(place.get("address"), dict):
                        continue
                    country = place["address"].get("addressCountry", "")
                    if isinstance(country, dict):
                        country = country.get("name", "")
                    if str(country).casefold() in ("de", "germany", "deutschland"):
                        declared_german.add(clean(item.get("name")))
        except (ValueError, TypeError):
            continue
    eligible = []
    for event in events:
        if (not event.is_valid or not relevant_title(event.title) or event.event_status in ("cancelled", "postponed")
                or event.end_date < today or event.start_date > today + timedelta(days=730)
                or (event.end_date - event.start_date).days > 31):
            continue
        if not event.has_location:
            locate(event)
        elif event.title not in declared_german:
            original = event.lat, event.lng, event.location_precision
            if not locate(event):
                continue
            event.lat, event.lng, event.location_precision = original
        if event.has_location and 47 <= event.lat <= 55.5 and 5.5 <= event.lng <= 15.5:
            eligible.append(event)
    return eligible


def load_discovered_sources(path, registered=()):
    payload = load_baseline(path)
    known = {canonical_url(source.url) for source in registered}
    result = []
    entries = payload.get("sources", [])
    if not isinstance(entries, list):
        return []
    for entry in entries[:32]:
        if not isinstance(entry, dict):
            continue
        url = canonical_url(entry.get("url", ""))
        if url and url not in known and entry.get("validated_at") and isinstance(entry.get("event_count"), int) and entry["event_count"] > 0:
            result.append(discovered_source(url))
            known.add(url)
    return result


def candidate_links(document, page_url):
    """Use all topical organizer links, not just the first 80 navigation links."""
    links = []
    for anchor in document.xpath('//a[@href]'):
        href = canonical_url(anchor.get("href"), page_url)
        if not href:
            continue
        label = " ".join(anchor.itertext())
        context = " ".join(anchor.getparent().itertext())[:700] if anchor.getparent() is not None else label
        if relevant_title(label + " " + href + " " + context):
            links.append(href)
    return list(dict.fromkeys(links))


def discover(seeds, fetcher, registered, previous=None, max_pages=80, max_sources=32, today=None, max_seconds=240):
    today = today or date.today()
    started = time.monotonic()
    known = {canonical_url(source.url) for source in registered}
    queue = deque()
    for seed in seeds:
        url = canonical_url(seed.get("url", ""))
        if url:
            queue.append((url, seed.get("region", "Deutschland"), 0))
    # Revalidate previously useful pages before they can be retained.
    for entry in sorted((previous or {}).get("sources", []), key=lambda row: row.get("validated_at", "")):
        url = canonical_url(entry.get("url", ""))
        if url:
            queue.append((url, entry.get("region", "Deutschland"), 1))
    region_queues = defaultdict(deque)
    for item in queue:
        region_queues[item[1]].append(item)
    turns = deque(region_queues)
    seen = set()
    candidates = []
    supported = defaultdict(deque)
    accepted = []
    regions = {seed.get("region", "Deutschland"): {"pages": 0, "accepted": 0, "errors": 0} for seed in seeds}
    errors = []
    queued = {item[0] for item in queue}
    while turns and len(seen) < max_pages and time.monotonic() - started < max_seconds:
        region = turns.popleft()
        url, region, depth = region_queues[region].popleft()
        if region_queues[region]:
            turns.append(region)
        if url in seen:
            continue
        seen.add(url)
        stats = regions.setdefault(region, {"pages": 0, "accepted": 0, "errors": 0})
        try:
            response = fetcher.fetch(url)
            if "html" not in response.content_type.lower():
                continue
            document = html.fromstring(response.text)
            stats["pages"] += 1
            events = eligible_events(document, url, today)
            state = "registered" if url in known else "supported" if events else "needs_adapter_or_no_upcoming_events"
            candidates.append({"url": url, "region": region, "status": state, "event_count": len(events)})
            if events and url not in known:
                supported[region].append({"url": url, "region": region, "validated_at": datetime.now(timezone.utc).isoformat(),
                                 "event_count": len(events)})
            if depth < 2:
                for link in candidate_links(document, url):
                    if link not in queued and len(queued) < 1200:
                        region_queues[region].append((link, region, depth + 1))
                        if region not in turns:
                            turns.append(region)
                        queued.add(link)
        except Exception as error:
            stats["errors"] += 1
            errors.append({"url": url, "region": region, "error": str(error)[:300]})
    # A finite weekly crawl must not remove a working source merely because
    # its turn fell outside this run's budget. Oldest validations go first on
    # the next scan; unseen sources expire after thirty days.
    failed_urls = {row["url"] for row in errors}
    for entry in (previous or {}).get("sources", []):
        url = canonical_url(entry.get("url", ""))
        try:
            validated = datetime.fromisoformat(entry.get("validated_at", ""))
            recent = datetime.now(timezone.utc) - validated < timedelta(days=30)
        except (ValueError, TypeError):
            recent = False
        if url and (url not in seen or url in failed_urls) and url not in known and recent:
            region = entry.get("region", "Deutschland")
            supported[region].append(entry)
            regions.setdefault(region, {"pages": 0, "accepted": 0, "errors": 0})
    selection = deque(supported)
    while selection and len(accepted) < max_sources:
        region = selection.popleft()
        accepted.append(supported[region].popleft())
        regions[region]["accepted"] += 1
        if supported[region]:
            selection.append(region)
    registry = {"generated_at": datetime.now(timezone.utc).isoformat(), "sources": accepted}
    report = {"generated_at": registry["generated_at"], "status": "partial" if errors else "ok",
              "mode": "public_calendar_link_discovery", "pages_attempted": len(seen),
              "budget_reached": bool(turns), "regions": regions, "candidates": candidates, "errors": errors,
              "registry": registry}
    return registry, report


def summarize(report):
    if not report.get("regions"):
        return
    lines = ["## Regional source discovery", "",
             f"Last scan: {report['generated_at']}. Pages attempted: {report['pages_attempted']}.",
             f"Validated pages in collection: {len(report['registry']['sources'])}.", "",
             "| Discovery region | Pages | Accepted pages | Errors |", "|---|---:|---:|---:|"]
    for region, row in report["regions"].items():
        lines.append(f"| {region} | {row['pages']} | {row['accepted']} | {row['errors']} |")
    lines += ["", "Regions describe the search scope, not a claim of complete event coverage.",
              "Unsupported pages remain in the JSON report and require a deterministic adapter."]
    text = "\n".join(lines) + "\n"
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(text)
    else:
        print(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=Path, default=BACKEND_ROOT / "discovery-seeds.json")
    parser.add_argument("--state", type=Path, default=Path(".cache/discovery-state.json"))
    parser.add_argument("--previous-report", type=Path)
    parser.add_argument("--out", type=Path, default=Path("public/discovered-sources.json"))
    parser.add_argument("--report", type=Path, default=Path("public/discovery-report.json"))
    parser.add_argument("--max-pages", type=int, default=80)
    parser.add_argument("--refresh-days", type=int, default=7)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--summarize", action="store_true", help="Summarize an existing report without network requests.")
    args = parser.parse_args(argv)
    if args.summarize:
        summarize(load_baseline(args.report))
        return 0
    previous = load_baseline(args.state) or load_baseline(args.previous_report)
    try:
        last_scan = datetime.fromisoformat(previous.get("generated_at", ""))
        fresh = datetime.now(timezone.utc) - last_scan < timedelta(days=args.refresh_days)
    except (ValueError, TypeError):
        fresh = False
    if fresh and not args.force and previous.get("registry") and any(r.get("pages", 0) for r in previous.get("regions", {}).values()):
        registry, report = previous["registry"], previous
    else:
        seeds = json.loads(args.seeds.read_text(encoding="utf-8"))["seeds"]
        settings = Settings.from_env()
        settings.request_timeout_seconds = min(settings.request_timeout_seconds, 8)
        settings.http_attempts = 1
        fetcher = Fetcher(settings, url_guard=ensure_public_url)
        registry, report = discover(seeds, fetcher, load_sources(), previous.get("registry"),
                                    max_pages=max(1, min(args.max_pages, 160)))
    write_report(registry, args.out)
    write_report(report, args.report)
    write_report(report, args.state)
    print(json.dumps({"pages": report["pages_attempted"], "accepted_sources": len(registry["sources"]),
                      "errors": len(report["errors"]), "report": str(args.report)}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
