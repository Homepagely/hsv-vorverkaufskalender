from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, urlencode, urlsplit
from zoneinfo import ZoneInfo

from club_profile import clean_title, https_url, parse_json_sales

UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
PROFILE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
PHASES = {"member": "Mitgliedervorverkauf", "general": "Freier Vorverkauf"}
MODES = {"member": {"member"}, "general": {"general"}, "both": set(PHASES)}
CAST = re.compile(
    r"(?P<label>Mitglieder(?:[- ]?vor)?verkauf|freier (?:vor)?verkauf)\s+ab\s+"
    r"(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4}|\d{2})(?!\d)"
    r"\s*(?:\(\s*(?:[a-zäöü]{2,3}\.?,?\s*)?|(?:um\s+)?)"
    r"(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s*Uhr\b", re.I
)
MATCH_DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)")


@dataclass(frozen=True)
class Event:
    phase: str
    start: datetime
    title: str
    url: str


@dataclass(frozen=True)
class Snapshot:
    updated: datetime
    events: dict[str, Event]


def load_clubs(directory, adapters):
    clubs = {}
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{path.name}: Profil muss ein Objekt sein")
        club_id = data.get("id")
        phases = data.get("phases")
        adapter = data.get("adapter")
        if (
            not isinstance(club_id, str)
            or not PROFILE_ID.fullmatch(club_id)
            or club_id != path.stem
            or not isinstance(adapter, str)
            or adapter not in adapters
            or not isinstance(phases, list)
            or not phases
            or any(not isinstance(phase, str) or phase not in PHASES for phase in phases)
            or len(set(phases)) != len(phases)
        ):
            raise ValueError(f"{path.name}: ID, Adapter oder Verkaufsphasen ungültig")
        clubs[club_id] = {
            "id": club_id,
            "adapter": adapter,
            "name": clean_title(data.get("name")),
            "source": https_url(data.get("source")),
            "phases": frozenset(phases),
        }
    if not clubs:
        raise ValueError("Keine Vereinsprofile vorhanden")
    return clubs


def four_digit_year(value):
    return int(value) + (2000 if len(value) == 2 else 0)


BVB_HEADER = ["Datum", "Anstoß", "Gegner", "Wettbewerb", "Mitglieder-Vorverkauf", "Freier Vorverkauf"]
BVB_SALE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2}),\s*(\d{1,2})(?::(\d{2}))? Uhr"
    r"(?: \(\d+ Tickets? pro (?:Mitglied|BVB-Fan)\))?"
)


def berlin_start(year, month, day, hour, minute):
    start = datetime(four_digit_year(year), int(month), int(day), int(hour), int(minute or 0), tzinfo=BERLIN)
    if start.utcoffset() != start.replace(fold=1).utcoffset():
        raise ValueError("Keine eindeutige Berliner Uhrzeit")
    return start


def parse_bvb(html, club, table_class):
    table = table_class()
    table.feed(html)
    events = {}
    in_listing = False
    matches = 0
    for row in table.rows:
        cells = [cell[0] for cell in row]
        if len(cells) == 6 and cells[:4] == BVB_HEADER[:4]:
            # The public HTML sometimes contains literal nonbreaking markup.
            cells[4] = re.sub(r"%/?nb%|\s", "", cells[4])
            if cells != BVB_HEADER:
                raise ValueError("BVB-Verkaufsspalten prüfen")
            in_listing = True
            continue
        if not in_listing:
            continue
        if len(cells) != 6:
            raise ValueError("BVB-Tabellenstruktur prüfen")
        date, _, opponent, competition, member, general = cells
        if competition != "Bundesliga" or date == "tba":
            continue
        game = MATCH_DATE.fullmatch(date)
        teams = re.fullmatch(r"(.+) \(([HA])\)", opponent)
        if not game or not teams:
            raise ValueError("BVB-Spielzeile prüfen")
        day, month, year = game.groups()
        game_day = datetime(four_digit_year(year), int(month), int(day)).date()
        season = game_day.year - (game_day.month < 7)
        rival, venue = teams.groups()
        title = f"BVB – {rival}" if venue == "H" else f"{rival} – BVB"
        matches += 1
        for phase, value in (("member", member), ("general", general)):
            if value in ("", "–", "-", "—", "tba"):
                continue
            sale = BVB_SALE.fullmatch(value)
            if not sale:
                raise ValueError("Unbekannte BVB-Verkaufsangabe")
            d, m, y, hh, mm = sale.groups()
            start = berlin_start(y, m, d, hh, mm)
            if not timedelta(0) <= game_day - start.date() <= timedelta(days=120):
                raise ValueError("BVB-Verkaufsdatum außerhalb des erwarteten Fensters")
            key = f"{season}|{venue}|{rival.casefold()}|{phase}"
            event = Event(phase, start, clean_title(f"{title}: {PHASES[phase]}"), club["source"])
            if key in events and events[key] != event:
                raise ValueError("Widersprüchliche BVB-Termine")
            events[key] = event
    if not matches:
        raise ValueError("Keine datierten BVB-Bundesligaspiele gefunden")
    return events


def parse_hertha(html, club, table_class):
    table = table_class()
    table.feed(html)
    events = {}
    matched_header = False
    match_rows = 0
    for row in table.rows:
        cells = [cell[0] for cell in row]
        if cells == ["Spieltag", "Datum", "Begegnung", "Tickets & Hinweise"]:
            matched_header = True
            continue
        if not matched_header or len(cells) != 4:
            continue
        day_no, game_date, game, info = cells
        game_match = MATCH_DATE.search(game_date)
        if not re.fullmatch(r"\d{1,2}", day_no) or not re.match(r"^Hertha BSC\s+[–—-]\s+", game) or not game_match:
            continue
        d, m, y = game_match.groups()
        game_day = datetime(four_digit_year(y), int(m), int(d)).date()
        match_rows += 1
        season = game_day.year - (game_day.month < 7)
        for marker in CAST.finditer(info):
            label, day, month, yr, hh, mm = marker.groups()
            phase = "general" if label.casefold().startswith("freier ") else "member"
            start = berlin_start(yr, month, day, hh, mm)
            if not timedelta(0) <= game_day - start.date() <= timedelta(days=120):
                raise ValueError("Hertha-Verkaufsdatum liegt außerhalb des erwarteten Fensters")
            event_id = f"{season}|{int(day_no)}|{phase}"
            event = Event(phase, start, clean_title(f"{game}: {PHASES[phase]}"), club["source"])
            if event_id in events and events[event_id] != event:
                raise ValueError("Widersprüchliche Hertha-Termine")
            events[event_id] = event
    if not match_rows:
        raise ValueError("Keine Hertha-Spielzeilen gefunden; HTML-Struktur prüfen")
    return events


def make_adapters(parse_hsv, table_class):
    def hsv(html, club):
        by_label = {label: phase for phase, label in PHASES.items()}
        return {
            key: Event(by_label[key.rsplit("|", 1)[1]], start, title, url)
            for key, (start, title, url) in parse_hsv(html, include_free=True).items()
        }

    def json_adapter(body, club):
        return {
            eid: Event({"member_presale": "member", "general_sale": "general"}[kind], start, title, url)
            for eid, (kind, start, title, url) in parse_json_sales(body, club).items()
        }

    return {
        "hsv": hsv,
        "hertha": lambda html, club: parse_hertha(html, club, table_class),
        "bvb": lambda html, club: parse_bvb(html, club, table_class),
        "json": json_adapter,
    }


def read_snapshot(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    return Snapshot(
        datetime.fromisoformat(data["updated"]),
        {
            eid: Event(event["phase"], datetime.fromisoformat(event["start"]), event["title"], event["url"])
            for eid, event in data["events"].items()
        },
    )


def cache_file(directory, club_id):
    return directory / (club_id + ".json")


def refresh_club(club, adapters, directory, fetch, now):
    # A network or parsing error never replaces the previous successful snapshot.
    fmt = "application/json" if club["adapter"] == "json" else "text/html"
    events = adapters[club["adapter"]](fetch(club["source"], fmt), club)
    events = {eid: event for eid, event in events.items() if event.phase in club["phases"]}
    path = cache_file(directory, club["id"])
    previous = read_snapshot(path)
    if (previous and any(event.start >= now for event in previous.events.values())
            and not any(event.start >= now for event in events.values())):
        raise ValueError("Unerwartet leer, letzter Stand bleibt erhalten")
    directory.mkdir(parents=True, exist_ok=True)
    data = {
        "updated": now.isoformat(),
        "events": {
            eid: {"phase": event.phase, "start": event.start.isoformat(), "title": event.title, "url": event.url}
            for eid, event in events.items()
        },
    }
    # Keep DTSTAMP and ETag stable when the source has not changed.
    if previous and previous.events == events:
        return len(events)
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return len(events)


def parse_selection(query, clubs):
    if len(query) > 4096:
        raise ValueError("Auswahl zu lang")
    pairs = parse_qsl(query, strict_parsing=True, max_num_fields=len(clubs), errors="strict", keep_blank_values=True)
    result = {}
    for key, value in pairs:
        club_id, _, mode = value.partition(":")
        if key != "club" or club_id in result or club_id not in clubs or mode not in MODES:
            raise ValueError("Ungültige Vereinsauswahl")
        if not MODES[mode] <= clubs[club_id]["phases"]:
            raise ValueError("Verkaufsphase bei diesem Verein nicht verfügbar")
        result[club_id] = mode
    return dict(sorted(result.items()))


def selected_events(directory, selection):
    events = {}
    updated = []
    for club_id, mode in selection.items():
        snapshot = read_snapshot(cache_file(directory, club_id))
        if snapshot is None:
            return None
        updated.append(snapshot.updated)
        for eid, event in snapshot.events.items():
            if event.phase in MODES[mode]:
                events[f"{club_id}|{eid}"] = (event.start, event.title, event.url)
    return events, max(updated)


def public_base(value):
    if not value:
        return ""
    parsed = urlsplit(https_url(value))
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("PUBLIC_BASE_URL muss eine HTTPS-Domain ohne Pfad sein")
    return value.rstrip("/")


def selector_page(clubs, selection, base, error=""):
    options = [("member", "Nur Mitglieder"), ("general", "Nur freier Verkauf"), ("both", "Beide")]
    groups = []
    for club_id, club in clubs.items():
        fields = ['<option value="">Nicht abonnieren</option>']
        for mode, label in options:
            if MODES[mode] <= club["phases"]:
                selected = " selected" if selection.get(club_id) == mode else ""
                fields.append(f'<option value="{mode}"{selected}>{label}</option>')
        groups.append(
            f'<label for="{club_id}">{escape(club["name"])}</label>'
            f'<select name="{club_id}" id="{club_id}">{"".join(fields)}</select>'
        )
    result = ""
    if error:
        result = f'<p class="result" role="alert">{escape(error)}</p>'
    elif selection:
        query = urlencode([("club", f"{club}:{mode}") for club, mode in selection.items()])
        link = escape(f"{base}/auswahl.ics?{query}")
        labels = dict(options)
        summary = "".join(
            f"<li>{escape(clubs[key]['name'])} · {labels[mode]}</li>"
            for key, mode in selection.items()
        )
        result = (
            f'<div class="result"><strong>Dein öffentliches Abo</strong><ul>{summary}</ul>'
            '<p><a href="' + link + '">Kalenderlink (.ics)</a></p>'
            '<p>Kopiere die Linkadresse und füge sie in deiner Kalender-App als Abonnement ein. '
            'Nicht einmalig importieren.</p></div>'
        )
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vorverkaufskalender · Codeshadow</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#111720;color:#eef3fb;font:1rem/1.6 system-ui,sans-serif}}
main{{margin:clamp(2rem,8vw,5rem) auto;padding:0 1.25rem;max-width:38rem}}
h1{{line-height:1.12;font-size:clamp(2rem,7vw,3.8rem);margin:.3rem 0 1rem}}
small{{color:#adc4e7}}form,.result{{padding:1.25rem;background:#1a2535;border:1px solid #3e506d;border-radius:.9rem}}
label{{display:block;font-weight:650;margin-bottom:.3rem}}select{{width:100%;margin-bottom:1rem}}
select,button{{font:inherit;padding:.6rem .8rem;border:1px solid #7295be;border-radius:.45rem}}
select{{background:#111720;color:inherit}}button{{background:#b3d4ff;color:#111720;font-weight:700;cursor:pointer}}
a{{color:#c3ddff}}.result{{margin-top:1rem}}.result p{{margin:.25rem 0}}
</style></head>
<body><main><small>Codeshadow · Vereinskalender · Beta</small><h1>Ticket­vorverkauf abonnieren</h1>
<p>Wähle Vereine und Verkaufsphasen. Du bekommst einen Kalenderlink für deine Auswahl.</p>
<form action="/auswahl/" method="get">{"".join(groups)}<button type="submit">Kalenderlink erstellen</button></form>
{result}<p><small>Unabhängiges Projekt. Wir übernehmen nur veröffentlichte Verkaufsstarts. Die Kalender-App aktualisiert nach ihrem eigenen Zeitplan.</small></p>
</main></body></html>""".encode()


def form_selection(query, clubs):
    if not query:
        return {}
    if len(query) > 4096:
        raise ValueError("Auswahl zu lang")
    pairs = parse_qsl(query, strict_parsing=True, max_num_fields=len(clubs), errors="strict", keep_blank_values=True)
    if len({key for key, _ in pairs}) != len(pairs) or any(key not in clubs for key, _ in pairs):
        raise ValueError("Ungültige Vereinsauswahl")
    result = parse_selection(urlencode([("club", f"{key}:{value}") for key, value in pairs if value]), clubs)
    if not result:
        raise ValueError("Wähle mindestens einen Verein.")
    return result
