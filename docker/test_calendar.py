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
