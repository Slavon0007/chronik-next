# Source validation — 2026-11-03

The user-supplied list is represented once per source in `backend/sources.json`. Collection uses public HTML and JSON-LD, without AI or authentication.

| Source | Collection URL | Status |
|---|---|---|
| Mittelalterlich Phantasie Spectaculum | https://spectaculum.de/ | Enabled; deterministic adapter validated |
| Drachenfest | https://www.drachenfest-ticketshop.info/termine-df-und-zdl | Enabled; deterministic adapter validated |
| LARP-Kalender | https://www.larpkalender.de/termine | Enabled; deterministic adapter validated |
| Sündenfrei | https://www.suendenfrei.tv/terminuebersicht | Enabled; deterministic adapter validated |
| Mittelalterkalender | https://mittelalterkalender.info/ | Enabled; deterministic adapter validated |
| Larp Radar | https://larp-radar.com/de/larps/country/germany | Enabled; deterministic adapter validated |
| EventGilde | https://eventgilde.com/events | Enabled; deterministic adapter validated |
| Realms of Mythodea / Live Adventure | https://realmsofmythodea.com/ | Enabled; deterministic adapter validated |
| HistoFaber | https://histofaber.de/termine-und-veranstaltungen/termine-2026 | HTTP 503 on homepage and calendar during validation 2026-11-03; adapter pending. |
| History Event | https://history-event.de/ | HTTP 503 during validation 2026-11-03; adapter pending. |
| Vehi Mercatus | https://vehi-mercatus.de/marktkalender/ | HTTP 401 for calendar and year page during validation 2026-11-03; no authentication bypass attempted. |

Additional active sources: Burg Satzvey, DoKomi and AnimagiC.

[Historisches Ritterturnier zu Dill](https://historisches-treiben.dill-hunsrueck.de/) uses the official date announcement on the homepage. Visitor details for previous editions are excluded.

Coverage limits: LARP-Kalender follows explicit next-page links, capped at ten pages. Mittelalterkalender reads the landing page and the full 2026/2027 date lists. Larp Radar reads the Germany country listing and its linked event pages. EventGilde reads the visible cards from its current and 2027 listings and their detail pages, capped at 24 pages. It does not claim to cover all database entries. Only listing seed pages expand to details; related events and login links are not crawled. No access controls are bypassed.

Live Adventure redirects to Realms of Mythodea. The detailed event announcements are used instead of the overview because dates can disagree. DrachenFest uses the official date page in its ticket shop, which is linked by its LARP site.

Unconfirmed/starred and cancelled organizer entries are excluded. Burg Satzvey dinner, workshop, seminar and reading entries are excluded. City/ZIP locations are approximate. Category, radius and date filters still apply to the published catalogue.

## Regionale Veranstaltungskalender

- [Festa Medievale](https://festa-medievale.de/): JSON-LD auf den verlinkten, angekündigten Marktseiten.
- [Marktkalendarium](https://marktkalendarium.de/maerkte2027.php): jährliche Tabellen mit Datum und Ort. Externe Veranstaltungslinks (auch Facebook) werden übernommen, aber nicht abgerufen.
- [Historische Tage Scherneck](https://historischer-markt-scherneck.de/programm.html): Veranstalterkalender und ergänzender Kalender von Im Team Event Media.
- [Mittelalter Netzwerk](https://mittelalter-netzwerk.de/veranstaltungen): öffentliche, recherchierte Einträge mit konkretem Termin und deutschem Ort. Netzwerkinterne Treffen und vorläufige Termine werden ausgelassen.

Für Orte ohne Veranstaltungskoordinaten nutzt der Import einen lokalen Auszug aus den [deutschen Postleitzahlen von GeoNames](https://download.geonames.org/export/zip/DE.zip), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Deutschsprachige Ortsnamen und PLZ wurden aus dem Original ausgewählt und die Koordinaten gerundet. Solche Kartenpunkte werden als ungefähre Positionen gekennzeichnet. Die Referenzkoordinaten einzelner Schlösser stammen aus Wikidata bzw. aus der Standortdokumentation der jeweiligen Burg.

## Historische Orte

Der Modus **Burgen & Museen** nutzt `public/heritage.json`, einen separaten
Katalog für Deutschland, Österreich und die Schweiz. Die offenen
[Wikidata-Daten (CC0)](https://www.wikidata.org/wiki/Wikidata:Licensing)
liefern Namen, Beschreibungen und Koordinaten. Die Museumssuche nutzt
Schlagwörter zur Epoche und erfasst daher eine Auswahl. Bei Burgen gehören
auch Ruinen und Burgställe zum Bestand.

`backend/heritage_curated.json` ergänzt offizielle Besuchsseiten und
veröffentlichte Öffnungszeiten. Befristete Angaben werden nach ihrem
Gültigkeitsdatum ausgeblendet. Der Katalog kann mit
`python -m backend.heritage` aktualisiert werden. Die Website wird aus der
gespeicherten Fassung gebaut und benötigt dabei keine externe Datenabfrage.

## Handwerk

Das Ortsverzeichnis enthält Postorte aus den GeoNames-Exporten
[DE](https://download.geonames.org/export/zip/DE.zip),
[AT](https://download.geonames.org/export/zip/AT.zip) und
[CH](https://download.geonames.org/export/zip/CH.zip), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Beim Build werden die Ortseinträge für die Suche gruppiert. Für Online-Shops
wird der bekannte Stadtmittelpunkt oder ein mittlerer PLZ-Punkt angezeigt.
Werkstattstandorte werden im Formular ausgewählt.


## Collection health and regional discovery — 2026-12-08

The daily Pages workflow publishes `collector-health.json`. It records pages fetched,
raw extracted/upcoming/located counts, invalid and unlocated entries, source errors,
previous extraction count and last successful extraction for each configured page.
A zero result, an extraction drop over 60%, HTTP/parser errors and exhausted pagination
budgets appear in the GitHub Actions summary and warnings. Reports and collection logs
are retained as Actions artifacts for 30 days. A partial source failure does not stop
healthy sources. A loss of more than 60% of the previous catalogue's **still upcoming**
events blocks deployment when the baseline had at least 20 upcoming events. Already
expired events do not trigger this guard. This detects regressions; it does not prove
that all events on the internet have been collected.

New regional sources:

- Die Burgenstraße tourism calendar: isolated event cards with their dates and locality.
- Regional-bei-dir: thematic Festival JSON-LD listing and its linked detail pages.
- Stadtmarketing Mölln: the official Spektakulum Mulne announcement; consecutive daily
  MusicEvent sessions merge into one card with daily hours.
- Wasserburg Heldrungen: the explicit date heading on the official market page.

Broad calendars use a title topic gate. Schema.org Festival, MusicEvent and other
explicit Event subtypes and location arrays are supported. Unrelated concerts and wine
festivals are excluded by the topic gate for these new sources.

`python -m backend.discovery` searches public regional calendar links using the seeds
in `backend/discovery-seeds.json`, with search scopes for all 16 federal states. It
rotates between regions so one large calendar cannot consume the entire crawl. The
normal scan runs at most once every seven days during the existing daily deployment.
Limits: 80 page attempts, two link levels, four minutes of scan time and 32 validated
source pages in the registry. A scan can exceed the time budget by the final request's
timeout. It uses no paid search API, AI or browser login. It searches this expanding
calendar/link graph; it is not a full-web search engine. The configured region is where
a link was found and does not certify event coverage of that region.

The published `discovery-report.json` lists attempted pages, errors, search scopes,
unsupported candidates and accepted pages. `discovered-sources.json` is consumed by the
daily collector. Automatic admission requires the existing schema parser to find a
current topical event, a German place/coordinate and a plausible date span. The same
gate is applied again during daily collection. Unsupported HTML remains a candidate
for an adapter; dates or locations are never guessed from an arbitrary whole page.
Pages outside a scan's budget retain their prior validation for at most 30 days and
are revisited oldest first. Both initial requests and redirects must resolve to public
network destinations; social login sites, files and credential-bearing URLs are skipped.
The ordinary robots.txt and host rate limits still apply.

To force a new scan, run `python -m backend.discovery --force`. To inspect diagnostics
without crawling, use `python -m backend.discovery --summarize --report public/discovery-report.json`
and `python -m backend.health --report public/collector-health.json`.
