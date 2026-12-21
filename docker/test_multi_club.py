from datetime import datetime, timedelta, timezone
from html import unescape
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread

from multi_club import load_clubs, make_adapters, parse_selection, refresh_club
from server import Table, ical, make_handler, parse

ROOT = Path(__file__).parent
ADAPTERS = make_adapters(parse, Table)
CLUBS = load_clubs(ROOT / "clubs", ADAPTERS)
NOW = datetime(2026, 12, 21, 20, tzinfo=timezone.utc)
HERTHA = (ROOT / "fixtures" / "hertha.html").read_text(encoding="utf-8")
HSV = """
<table><tr><td>Bundesliga</td><td>02.01.27</td><td>HSV</td><td>-</td><td>Werder Bremen</td>
<td>Mitgl.-VVK:<br>24.12. ab 10 Uhr<br>Freier VVK: 26.12. ab 12:30 Uhr</td></tr></table>
"""


def test_adapters():
    phase_dates = {
        event.title: event.start.isoformat()
        for event in ADAPTERS["hertha"](HERTHA, CLUBS["hertha"]).values()
    }
    assert phase_dates == {
        "Hertha BSC – 1. FC Nürnberg: Freier Vorverkauf": "2026-12-23T10:00:00+01:00",
        "Hertha BSC – VfL Bochum: Mitgliedervorverkauf": "2026-12-23T10:00:00+01:00",
        "Hertha BSC – VfL Bochum: Freier Vorverkauf": "2026-12-30T10:00:00+01:00",
    }
    club = {"id": "test", "source": "https://example.test/tickets"}
    sample = lambda kind: {"id": kind, "kind": kind, "title": kind, "starts_at": "2027-01-01T10:00:00+01:00"}
    data = {"events": [sample(kind) for kind in ("member_presale", "general_sale", "kickoff")]}
    parsed = ADAPTERS["json"](json.dumps(data), club)
    assert {key: event.phase for key, event in parsed.items()} == {"member_presale": "member", "general_sale": "general"}
    assert set(CLUBS) >= {"hsv", "hertha"}
    expanded = dict(CLUBS, test=dict(club, phases={"member"}))
    assert parse_selection("club=test:member", expanded) == {"test": "member"}
    for query in ("club=test:general", "club=test:both", "club=hsv:member&club=hsv:general"):
        try:
            parse_selection(query, expanded)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Rejected selection was accepted: {query}")


def test_http():
    with TemporaryDirectory() as tmp:
        directory = Path(tmp) / "clubs"
        cache = Path(tmp) / "hsv.ics"
        route = "/lokaler-test-token-12345/hsv.ics"
        legacy = ical(parse(HSV), NOW)
        cache.write_bytes(legacy)
        host = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(route, cache, (CLUBS, directory, "https://example.test"), lambda: NOW)
        )
        worker = Thread(target=host.serve_forever, daemon=True)
        worker.start()

        def fetch(path, headers=None):
            client = HTTPConnection("127.0.0.1", host.server_port, timeout=3)
            try:
                client.request("GET", path, headers=headers or {})
                response = client.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            finally:
                client.close()

        def update(club_id, fixture, at=NOW):
            return refresh_club(CLUBS[club_id], ADAPTERS, directory, lambda url, mime: fixture, at)

        path = "/auswahl.ics?club=hertha:both&club=hsv:member"
        try:
            assert fetch("/")[0] == 404
            assert fetch("/hsv.ics")[0] == 404
            assert fetch("/healthz")[0] == 200 and fetch(route)[2] == legacy
            assert fetch(path)[0] == 503
            assert update("hsv", HSV) == 2
            assert fetch(path)[0] == 503  # No misleading partial aggregate on cold start.
            assert fetch("/auswahl.ics?club=hsv:member")[0] == 200
            assert update("hertha", HERTHA) == 3
            status, headers, combined = fetch(path)
            assert status == 200 and headers["Content-Type"].startswith("text/calendar")
            assert combined.count(b"BEGIN:VEVENT") == 4
            assert b"20270123T120000Z" not in combined and b"20261226T113000Z" not in combined
            assert b"20261230T090000Z" in combined and b"20261224T090000Z" in combined
            assert fetch("/auswahl.ics?club=hsv:member&club=hertha:both", {"If-None-Match": headers["ETag"]})[0] == 304
            assert fetch("/auswahl.ics?club=hertha:member")[2].count(b"BEGIN:VEVENT") == 1
            assert fetch("/auswahl.ics?club=hertha:general")[2].count(b"BEGIN:VEVENT") == 2
            assert fetch("/auswahl.ics?club=hsv:general")[2].count(b"BEGIN:VEVENT") == 1
            assert fetch("/auswahl.ics?club=hsv:both")[2].count(b"BEGIN:VEVENT") == 2
            for bad in (
                "/auswahl.ics", "/auswahl.ics?club=https://127.0.0.1:general", "/auswahl.ics?club=hsv:unknown",
                "/auswahl.ics?url=https://www.hsv.de/", "/auswahl.ics?club=hsv:member&club=hsv:general",
            ):
                assert fetch(bad)[0] == 400
            status, _, page = fetch("/auswahl/?hsv=member&hertha=both")
            assert status == 200 and b"lokaler-test-token" not in page
            link = unescape(re.search(rb'href="([^"]+\.ics[^"]+)"', page)[1].decode())
            assert link.startswith("https://example.test/")
            assert fetch(link.removeprefix("https://example.test"))[2] == combined
            assert fetch("/auswahl/?hsv=&hertha=")[0] == 400

            # Confirm successful updates preserve the UID, but failed/empty scrapes retain a good cache.
            before = re.findall(rb"UID:[^\r]+", combined)
            moved = HERTHA.replace("30.12.26 (Mi., 10:00 Uhr)", "31.12.26 (Do., 10:00 Uhr)")
            assert update("hertha", moved, NOW + timedelta(hours=4)) == 3
            shifted = fetch(path)[2]
            assert re.findall(rb"UID:[^\r]+", shifted) == before
            assert b"20261231T090000Z" in shifted and b"20261230T090000Z" not in shifted
            assert update("hertha", moved, NOW + timedelta(hours=8)) == 3
            assert fetch(path)[2] == shifted
            empty = re.sub(r"(freier Verkauf|Mitgliederverkauf) ab [^<]+?\)", "Details folgen", moved)
            for outage in ("<html>HTTP up but no listing</html>", empty):
                try:
                    update("hertha", outage)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Invalid source replaced good cache")
                assert fetch(path)[2] == shifted

            def bad_fetch(*args):
                raise OSError("network down")
            try:
                refresh_club(CLUBS["hertha"], ADAPTERS, directory, bad_fetch, NOW)
            except OSError:
                pass
            else:
                raise AssertionError("network error was not surfaced")
            assert fetch(path)[2] == shifted and fetch(route)[2] == legacy
        finally:
            host.shutdown()
            host.server_close()
            worker.join(timeout=3)


if __name__ == "__main__":
    test_adapters()
    test_http()
    print("Vereinsauswahl, Verkaufsphasen, Abolink, Fehlerfälle und alter Feed geprüft")

