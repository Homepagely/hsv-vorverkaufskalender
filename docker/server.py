from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib, os, re, threading
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from club_profile import load_profile, parse_json_feed
from multi_club import (berlin_start, form_selection, load_clubs, make_adapters, parse_selection,
                        public_base, refresh_club, selected_events, selector_page)
from zoneinfo import ZoneInfo
from urllib.parse import urljoin, urlsplit

SOURCE = "https://www.hsv.de/tickets/ticketinfos"
BERLIN = ZoneInfo("Europe/Berlin")
UTC = timezone.utc

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
KINDS = re.compile(r"(Mitgl\.?\s*[-–]?\s*VVK|Mitglieder\s*[-–]?\s*Vorverkauf|Freier\s+(?:VVK|Vorverkauf))\s*:", re.I)
START = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})?\s*(?:ab|um)\s*(\d{1,2})(?:[.:](\d{2}))?\s*Uhr\b",re.I)
MATCH = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)")
def norm(s): return " ".join(s.split())
class Table(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self, tag, attrs):
        if tag=="tr": self.row=[]
        if tag in ("td","th") and self.row is not None: self.cell=[[],[]]
        if self.cell is not None:
            if tag in ("p","div","br","li"): self.cell[0].append(" ")
            if tag=="a":
                link=dict(attrs).get("href","")
                if link: self.cell[1].append(urljoin(SOURCE,link))
    def handle_endtag(self, tag):
        if tag in ("td","th") and self.row is not None and self.cell is not None:
            self.row.append((norm("".join(self.cell[0])),self.cell[1])); self.cell=None
        if tag=="tr" and self.row is not None: self.rows.append(self.row); self.row=None; self.cell=None
        if tag in ("p","div","li") and self.cell is not None: self.cell[0].append(" ")
    def handle_data(self, data):
        if self.cell is not None: self.cell[0].append(data)
def year(s): return int(s)+(2000 if len(s)==2 else 0)
def parse(html, include_free=False):
    parser=Table(); parser.feed(html)
    events={}; match_rows=0
    for row in parser.rows:
        if len(row)<6: continue
        cells=[i[0] for i in row]
        date=MATCH.search(cells[1])
        hsvs=[i for i in (2,3,4) if cells[i].casefold() in ("hsv","hamburger sv")]
        if not date or len(hsvs)!=1: continue
        home=cells[2]; away=cells[4] if cells[3] in ("-","–","—",":","") else cells[3]
        if not home or not away: continue
        match_rows+=1
        day,month,y=date.groups()
        game=datetime(year(y),int(month),int(day),tzinfo=BERLIN)
        info=cells[5] if cells[3] in ("-","–","—",":","") else cells[4]
        sources=[l for _,links in row for l in links if urlsplit(l).hostname in ("hsv.de","www.hsv.de") and "/ticketinfos-" in urlsplit(l).path]
        markers=list(KINDS.finditer(info))
        for i,k in enumerate(markers):
            snippet=info[k.end():markers[i+1].start() if i+1<len(markers) else len(info)]
            # A later kickoff, draw or queue time must not fill an open sale.
            snippet = re.sub(
                r"^\s*(?:am\s+)?(?:(?:Mo|Di|Mi|Do|Fr|Sa|So)\.?,?\s*)?(?:den\s+)?",
                "", snippet, flags=re.I,
            )
            m = START.match(snippet)
            if not m: continue
            d,mo,y,h,mi=m.groups()
            mode="Freier Vorverkauf" if k[1].lower().startswith("freier") else "Mitgliedervorverkauf"
            if mode == "Freier Vorverkauf" and not include_free: continue
            sale_year = year(y) if y else game.year - ((int(mo), int(d)) > (game.month, game.day))
            sale = berlin_start(str(sale_year), mo, d, h, mi)
            if not timedelta(0) <= game.date() - sale.date() <= timedelta(days=120):
                raise ValueError("HSV-Verkaufsdatum außerhalb des erwarteten Fensters")
            season=game.year-(game.month<7)
            key="|".join((str(season),home.casefold(),away.casefold(),mode))
            if key in events and events[key][0] != sale:
                raise ValueError("Widersprüchliche HSV-Termine")
            events[key]=(sale,f"{home} – {away}: {mode}",sources[0] if sources else SOURCE)
    if not match_rows: raise ValueError("Keine HSV-Spielzeilen gefunden; HTML-Struktur prüfen")
    return events
def esc(s): return s.replace("\\","\\\\").replace(";","\\;").replace(",","\\,").replace("\n","\\n")
def fold(line):
    lines=[]; current=""; limit=75
    for c in line:
        if len((current+c).encode())>limit:
            lines.append(current); current=" "; limit=75
        current+=c
    return "\r\n".join(lines+[current])
def stamp(d): return d.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
def ical(events,now,profile=None,*,updated=None):
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Private Tools//HSV Vorverkauf//DE","CALSCALE:GREGORIAN","X-WR-CALNAME:HSV Ticketvorverkauf"]
    if profile:
        lines[2] = "PRODID:-//Vorverkaufskalender//DE"
        lines[-1] = "X-WR-CALNAME:" + esc(profile["name"])
    for key,(sale,title,link) in sorted(events.items(),key=lambda x:x[1][0]):
        if sale<now-timedelta(days=1): continue
        uid=hashlib.sha256(key.encode()).hexdigest()[:32]+("@vorverkaufskalender" if profile else "@hsv-vorverkauf")
        lines.extend(["BEGIN:VEVENT","UID:"+uid,"DTSTAMP:"+stamp(updated or now),"DTSTART:"+stamp(sale),
                      "DTEND:"+stamp(sale+timedelta(minutes=15)),"SUMMARY:"+esc(title),
                      "DESCRIPTION:"+esc("Veröffentlichter Vorverkaufsbeginn. Quelle: "+link),
                      "URL:"+link,"TRANSP:TRANSPARENT","END:VEVENT"])
    return ("\r\n".join(map(fold,lines+["END:VCALENDAR"]))+"\r\n").encode()
def make_handler(route, cache, multi=None, now_fn=lambda: datetime.now(UTC), *, calendar_name="Ticketvorverkauf"):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def write_feed(self, body):
            tag = '"' + hashlib.sha256(body).hexdigest() + '"'
            unchanged = self.headers.get("If-None-Match") == tag
            self.send_response(304 if unchanged else 200)
            self.send_header("ETag", tag)
            self.send_header("Content-Type", "text/calendar; charset=utf-8")
            self.send_header("Cache-Control", "private, max-age=300")
            self.send_header("X-Robots-Tag", "noindex")
            self.end_headers()
            if not unchanged:
                self.wfile.write(body)

        def public_routes(self, requested):
            clubs, directory, base = multi
            if requested.path in ("/auswahl", "/auswahl/"):
                try:
                    selection = form_selection(requested.query, clubs)
                    status = 200
                    error = ""
                except ValueError as exc:
                    selection = {}
                    status = 400
                    error = str(exc)
                body = selector_page(clubs, selection, base, error)
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)
                return
            try:
                selection = parse_selection(requested.query, clubs)
                if not selection:
                    raise ValueError("Mindestens einen Verein auswählen")
            except ValueError:
                self.send_error(400, "Invalid calendar selection")
                return
            try:
                data = selected_events(directory, selection)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                print(f"Vereinscache nicht lesbar: {exc}", flush=True)
                data = None
            if data is None:
                self.send_error(503, "Calendar temporarily unavailable")
                return
            events, updated = data
            self.write_feed(ical(events, now_fn(), {"name": calendar_name}, updated=updated))

        def do_GET(self):
            requested = urlsplit(self.path)
            path = requested.path
            if multi is not None and path in ('/auswahl', '/auswahl/', '/auswahl.ics'):
                self.public_routes(requested)
                return
            if path not in (route, "/healthz"):
                self.send_error(404)
                return
            try:
                body = cache.read_bytes()
            except FileNotFoundError:
                body = b""
            if path == "/healthz":
                ready = body.startswith(b"BEGIN:VCALENDAR\r\n") and body.endswith(b"END:VCALENDAR\r\n")
                self.send_response(200 if ready else 503)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Robots-Tag", "noindex")
                self.end_headers()
                self.wfile.write(b"ready\n" if ready else b"not ready\n")
                return
            if not body:
                self.send_error(503, "Kalender noch nicht geladen")
                return
            self.write_feed(body)
    return Handler

def fetch_source(source, mime):
    request = Request(source, headers={"User-Agent": "Vorverkaufskalender/1.1", "Accept": mime})
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        body = response.read(8_000_001)
        if len(body) > 8_000_000:
            raise ValueError("Quelle zu groß")
        if response.headers.get_content_type() != mime:
            raise ValueError("Unerwarteter Content-Type")
        return body.decode(response.headers.get_content_charset() or "utf-8")


def update_legacy(cache, events, now, profile=None):
    if cache.exists() and not any(start >= now for start, _, _ in events.values()):
        starts = re.findall(rb"^DTSTART:(\d{8}T\d{6}Z)", cache.read_bytes(), re.M)
        if any(start >= stamp(now).encode() for start in starts):
            raise ValueError("Keine kommenden Termine, letzter Feed bleibt erhalten")
    payload = ical(events, now, profile)
    cache.parent.mkdir(parents=True, exist_ok=True)
    temp = cache.with_suffix(".tmp")
    temp.write_bytes(payload)
    temp.replace(cache)
    return payload.count(b"BEGIN:VEVENT")


def main():
    lock=threading.Lock()
    token=os.environ.get("FEED_TOKEN","").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{20,}",token): raise SystemExit("FEED_TOKEN setzen (mindestens 20 URL-sichere Zeichen)")
    profile=load_profile(os.environ.get("CLUB_PROFILE"))
    source=profile["source"] if profile else SOURCE
    route="/"+token+"/"+(profile["id"] if profile else "hsv")+".ics"
    interval=max(900, int(os.environ.get("CHECK_SECONDS", "604800")))
    include_free=os.environ.get("INCLUDE_FREE", "0") == "1"
    cache=Path(os.environ.get("ICS_CACHE","/tmp/"+(profile["id"] if profile else "hsv")+".ics"))
    multi = None
    if os.environ.get("MULTI_CLUB") == "1":
        if profile:
            raise SystemExit("MULTI_CLUB kann nicht mit CLUB_PROFILE kombiniert werden")
        adapters = make_adapters(parse, Table)
        clubs = load_clubs(Path(__file__).with_name("clubs"), adapters)
        directory = Path(os.environ.get("MULTI_CACHE_DIR", str(cache.parent / "club-calendars")))
        base = public_base(os.environ.get("PUBLIC_BASE_URL"))
        multi = clubs, directory, base
        multi_interval = max(900, int(os.environ.get("MULTI_CHECK_SECONDS", "86400")))

        def multi_updater(club):
            retry = 900
            while True:
                now = datetime.now(UTC)
                try:
                    count = refresh_club(club, adapters, directory, fetch_source, now)
                    print(f"{now.isoformat()} {club['id']} OK: {count} Termine aus der Quelle", flush=True)
                    retry = 900
                    delay = multi_interval
                except Exception as exc:
                    print(f"{club['id']} Quellabruf fehlgeschlagen: {exc}", flush=True)
                    delay = retry
                    retry = min(multi_interval, retry * 2)
                threading.Event().wait(delay)

        for club in clubs.values():
            threading.Thread(target=multi_updater, args=(club,), daemon=True).start()
    def refresh():
        try:
            decoded = fetch_source(source, "application/json" if profile else "text/html")
            events = parse_json_feed(decoded, profile) if profile else parse(decoded, include_free=include_free)
            now = datetime.now(UTC)
            count = update_legacy(cache, events, now, profile)
            print(f"{now.isoformat()} OK: {count} Termine", flush=True)
        except Exception as e: print(f"Quellabruf fehlgeschlagen: {e}",flush=True)
    def updater():
        while True:
            with lock: refresh()
            threading.Event().wait(interval)
    threading.Thread(target=updater,daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8080"))),make_handler(route, cache, multi)).serve_forever()
if __name__=="__main__": main()
