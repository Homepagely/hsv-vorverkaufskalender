import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

def https_url(value):
    if not isinstance(value, str) or re.search(r'[\s\x00-\x1f\x7f]', value):
        raise ValueError("Eine gültige HTTPS-URL ist erforderlich")
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
        raise ValueError("Eine gültige HTTPS-URL ohne Zugangsdaten ist erforderlich")
    return value

def clean_title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 160 or re.search(r'[\x00-\x1f\x7f]', value):
        raise ValueError("Ungültiger Titel")
    return value.strip()

def load_profile(path):
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("adapter") != "json" or not isinstance(data.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", data["id"]) or data["id"] == "hsv":
        raise ValueError("Ungültiges Vereinsprofil (Adapter json, eindeutige ID außer hsv)")
    return {"id": data["id"], "name": clean_title(data.get("name")), "source": https_url(data.get("source"))}

def parse_json_sales(body, profile, kinds=("member_presale", "general_sale")):
    data = json.loads(body)
    if not isinstance(data, dict) or not isinstance(data.get("events"), list) or len(data["events"]) > 1000:
        raise ValueError("Unerwartetes JSON-Format (events)")
    events = {}
    seen = set()
    for entry in data["events"]:
        if not isinstance(entry, dict):
            raise ValueError("Ungültiger Termin")
        eid = entry.get("id")
        if not isinstance(eid, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", eid) or eid in seen:
            raise ValueError("Fehlende oder doppelte Termin-ID")
        seen.add(eid)
        kind = entry.get("kind")
        if kind not in ("member_presale", "general_sale", "kickoff"):
            raise ValueError("Unbekannte Terminart")
        if kind not in kinds:
            continue
        stamp = entry.get("starts_at")
        if not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})", stamp):
            raise ValueError("Termin braucht Datum, Uhrzeit und UTC-Offset")
        start = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        events[eid] = (kind, start, clean_title(entry.get("title")), https_url(entry.get("url", profile["source"])))
    return events


def parse_json_feed(body, profile):
    return {
        profile["id"] + "|" + eid: (start, title, url)
        for eid, (_, start, title, url) in parse_json_sales(body, profile, ("member_presale",)).items()
    }
