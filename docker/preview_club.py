"""Generate an ICS preview offline using the production profile parser."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from club_profile import load_profile, parse_json_feed
from server import UTC, ical


def main():
    parser = argparse.ArgumentParser(description="Vereinsprofil und Termin-JSON offline als ICS prüfen")
    parser.add_argument("profile", type=Path)
    parser.add_argument("events", type=Path)
    parser.add_argument("--as-of", help="Optionale RFC-3339-Uhrzeit mit UTC-Offset für historische Testdaten")
    args = parser.parse_args()
    try:
        now = datetime.fromisoformat(args.as_of.replace("Z", "+00:00")) if args.as_of else datetime.now(UTC)
        if now.utcoffset() is None:
            raise ValueError("--as-of braucht einen UTC-Offset")
        profile = load_profile(args.profile)
        with args.events.open("rb") as source:
            raw = source.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("Termin-JSON zu groß")
        data = parse_json_feed(raw.decode("utf-8"), profile)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Vorschau nicht erstellt: {exc}\n")
    sys.stdout.buffer.write(ical(data, now, profile))


if __name__ == "__main__":
    main()
