"""Loopback-only preview using synthetic fixtures and a frozen calendar clock."""
from dataclasses import replace
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from multi_club import load_clubs, make_adapters, refresh_club
from server import Table, make_handler, parse

ROOT = Path(__file__).parent
NOW = datetime(2026, 12, 21, 20, tzinfo=timezone.utc)


def main():
    adapters = make_adapters(parse, Table)

    def demo_events(body, profile):
        events = adapters[profile["adapter"]](body, profile)
        return {
            eid: replace(event, title="DEMO · " + event.title, url=profile["source"])
            for eid, event in events.items()
        }

    profiles = load_clubs(ROOT / "clubs", adapters)
    clubs = {}
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for key in ("hsv", "hertha", "bvb"):
            fixture = (ROOT / "fixtures" / f"{key}.html").read_text(encoding="utf-8")
            club = dict(profiles[key], source=f"https://example.test/{key}", name="DEMO · " + profiles[key]["name"])
            clubs[key] = club
            refresh_club(club, {club["adapter"]: demo_events}, directory, lambda *_: fixture, NOW)
        handler = make_handler(
            None, directory / "unused", (clubs, directory, ""), lambda: NOW,
            calendar_name="DEMO · Ticketvorverkauf",
        )
        with ThreadingHTTPServer(("127.0.0.1", 8765), handler) as host:
            print("Demo mit festen Testdaten · http://127.0.0.1:8765/auswahl/", flush=True)
            try:
                host.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
