from server import parse, ical, UTC
from datetime import datetime
import re
def table(content, day="02.01.27"):
    return "<table><tr><td>Bundesliga</td><td>"+day+"</td><td>HSV</td><td>-</td><td>Werder Bremen</td><td>"+content+"</td></tr></table>"
now=datetime(2026,12,17,tzinfo=UTC)
first=parse(table("Mitgl.-VVK:<br>19.12. ab 10 Uhr<br>Freier VVK: 21.12. ab 12:30 Uhr"), include_free=True)
shift=parse(table("Mitgl.-VVK: 20.12. ab 10 Uhr"))
empty=parse(table("Infos folgen"))
a=ical(first,now); b=ical(shift,now)
assert len(parse(table("Mitgl.-VVK: 19.12. ab 10 Uhr<br>Freier VVK: 21.12. ab 12:30 Uhr"))) == 1
assert not empty and len(first)==2 and len(shift)==1
assert b"20261219T090000Z" in a and b"20261221T113000Z" in a
assert re.search(rb"UID:[^\r]+",a)[0] == re.search(rb"UID:[^\r]+",b)[0]
assert len(a.split(b"BEGIN:VEVENT"))==3
assert max(map(len,a.split(b"\r\n")))<=75
try: parse("<html>outage</html>")
except ValueError: pass
else: raise AssertionError("changed layout accepted")
print("Parser/ICS tests OK")

from pathlib import Path
import json
from club_profile import load_profile, parse_json_feed
examples = Path(__file__).resolve().parents[1] / "examples"
profile = load_profile(examples / "verein.profile.json")
fixture = json.loads((examples / "vereinstermine.json").read_text())
custom = parse_json_feed(json.dumps(fixture), profile)
output = ical(custom, now, profile)
assert len(custom) == 1 and b"DTSTART:20270112T090000Z" in output
assert b"X-WR-CALNAME:Beispiel FC" in output and b"Freier Vorverkauf" not in output
fixture["events"][0]["starts_at"] = "2027-01-13T10:00:00+01:00"
moved = ical(parse_json_feed(json.dumps(fixture), profile), now, profile)
assert re.search(rb"UID:[^\r]+", output)[0] == re.search(rb"UID:[^\r]+", moved)[0]
fixture["events"][0]["starts_at"] = "2027-01-13T10:00:00"
try:
    parse_json_feed(json.dumps(fixture), profile)
except ValueError:
    pass
else:
    raise AssertionError("timezone missing")
print("Club profile tests OK")

# Separate club IDs prevent collisions even when upstream IDs are the same.
fixture["events"][0]["starts_at"] = "2027-01-12T10:00:00+01:00"
other = dict(profile, id="muster-sv", name="Muster SV")
other_feed = ical(parse_json_feed(json.dumps(fixture), other), now, other)
assert re.search(rb"UID:[^\r]+", output)[0] != re.search(rb"UID:[^\r]+", other_feed)[0]

# Exercise production HTTP routing without making any source request.
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from server import make_handler

with TemporaryDirectory() as tmp:
    cache = Path(tmp) / "beispiel-fc.ics"
    route = "/lokaler-test-token-12345/beispiel-fc.ics"
    host = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(route, cache))
    worker = Thread(target=host.serve_forever, daemon=True)
    worker.start()

    def get(path, headers=None):
        with_connection = HTTPConnection("127.0.0.1", host.server_port, timeout=3)
        try:
            with_connection.request("GET", path, headers=headers or {})
            response = with_connection.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            with_connection.close()

    try:
        assert get("/healthz")[0] == 503
        assert get(route)[0] == 503
        cache.write_bytes(output)
        assert get("/healthz")[2] == b"ready\n"
        assert get("/")[0] == get("/beispiel-fc.ics")[0] == get(route.replace("beispiel-fc", "muster-sv"))[0] == 404
        status, headers, body = get(route)
        assert status == 200 and body == output
        assert get(route, {"If-None-Match": dict(headers)["ETag"]})[0] == 304
    finally:
        host.shutdown()
        host.server_close()
        worker.join(timeout=3)
print("Club feed and health checks OK")
