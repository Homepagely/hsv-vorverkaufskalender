# Vorverkaufskalender mit Docker

Kleiner eigenständiger Dienst ohne KI, Datenbank oder Kalender-Login. Er liest beim Start und danach einmal pro Woche die öffentliche HSV-Ticketübersicht der Männer (Heim- und Auswärtsspiele). Standardmäßig werden nur explizit datierte Mitgliedervorverkäufe übernommen, nicht Spielbeginn, „Infos folgen“ oder „Hier buchen“. Es gibt keinen Login, Warteschlangenzugriff oder Ticketkauf.

## Coolify / Docker
1. Als eigene Dockerfile-App bereitstellen: in Coolify Build-Strategie **Dockerfile**, Basisverzeichnis `/docker`, Dockerfile `/Dockerfile`, interner Port **8080**, eigene HTTPS-Domain. Für Healthchecks GET `/healthz` statt `/` verwenden. Der Check braucht kein Feed-Token und liefert 200, sobald eine Kalenderdatei bereitliegt, zuvor 503. Eine ältere zwischengespeicherte Datei bleibt nach Abruffehlern verfügbar; für Aktualität die Logs prüfen.
2. FEED_TOKEN als geheimen, URL-sicheren Wert (mindestens 20 Zeichen) setzen, z.B. aus `openssl rand -hex 24`. Nicht ins Repo schreiben. Die URL kann lesen, wer sie kennt.
3. Optional: `CHECK_SECONDS` ändert das Prüfintervall (Standard: 604800 Sekunden, Minimum: 900). Mit `INCLUDE_FREE=1` werden zusätzlich datierte freie Vorverkäufe aufgenommen.
4. Für den letzten erfolgreichen Stand nach Neustarts einen persistenten Ordner /data einhängen und ICS_CACHE=/data/hsv.ics setzen; er muss für UID 10001 schreibbar sein. Ohne Volume liegt die Datei in /tmp.
5. Nach Start per HTTPS auf /<FEED_TOKEN>/hsv.ics prüfen. Ohne korrektes Token antwortet der Dienst 404. Die URL nur mit den gewünschten Abonnenten teilen. Bei Parser-/Netzfehlern bleibt der letzte erfolgreiche Feed erhalten; wenn noch kein Feed erzeugt wurde, antwortet der Dienst mit 503. Logs mit OK und Terminzahlen prüfen. Reverse-Proxy-Access-Logs für den Feed-Pfad nicht öffentlich machen.

## Optionale Vereinsauswahl

- `MULTI_CLUB=1` schaltet `/auswahl/` und die dort erzeugten **öffentlichen** Sammelfeeds ein. Ohne diesen Schalter bleiben diese Pfade 404. Bestehende token-geschützte URLs (und `INCLUDE_FREE` für das bestehende HSV-Abo) ändern sich nicht. Nicht zusammen mit `CLUB_PROFILE` aktivieren.
- Optional `PUBLIC_BASE_URL=https://kalender.example.org` setzen, damit die Auswahlseite einen absoluten Link mit deiner öffentlichen HTTPS-Domain ausgibt. Andernfalls nutzt sie einen relativen Link, dessen Adresse der Browser beim Kopieren vervollständigt.
- Die Vereinsprofile unter `docker/clubs/` werden beim Start geladen. Pro Verein wird die Quelle nach dem Start standardmäßig täglich aktualisiert (`MULTI_CHECK_SECONDS=86400`, Minimum 900 Sekunden). Bei einem Fehler wird der letzte erfolgreiche Stand weiter ausgeliefert und nach 15 Minuten erneut geprüft. Bei weiteren Fehlern verdoppelt sich die Wartezeit bis zum regulären Intervall. Der HSV-Einzelfeed hat einen eigenen Abrufzyklus. Die Abonnenten lösen selbst keine Abrufe der Vereinsseiten aus.
- Optional `MULTI_CACHE_DIR=/data/club-calendars` auf einem für UID 10001 schreibbaren Volume setzen. Standard: Ordner `club-calendars` neben `ICS_CACHE` (ohne eigenes Volume also `/tmp/club-calendars`). Ohne Volume geht der Zwischenspeicher beim Austausch des Containers verloren. Ist beim Erststart ein ausgewählter Verein noch nicht geladen, antwortet der kombinierte Feed mit 503 anstatt still Termine wegzulassen. Andere Vereine und der bisherige Feed sind davon unabhängig.
- Beispielauswahl: `/auswahl.ics?club=hsv%3Amember&club=hertha%3Aboth`. Es sind nur bekannte Vereins-IDs und je Verein unterstützte Phasen zulässig.
- Das bestehende `/healthz` prüft weiterhin nur die Verfügbarkeit des Einzelabos. Für den Sammelfeed nach dem Deploy die Auswahlseite und den erzeugten Link prüfen.

## Kalender abonnieren
Den HTTPS-Link als Kalender abonnieren (Google Kalender im Browser: Andere Kalender → Per URL; Apple Kalender: Kalenderabonnement). Nicht als Datei importieren. Abruf der HSV-Seite und Aktualisierung durch die Kalender-App laufen getrennt. Der Client kann verspätet aktualisieren; für einen sofortigen Hinweis bei Veröffentlichung wäre zusätzlich ein Push nötig.

## Offline-Vorschau
Aus dem Repo-Hauptordner `python3 docker/demo.py` starten und [die Auswahl](http://127.0.0.1:8765/auswahl/) öffnen. Der Server lauscht nur auf der lokalen Schnittstelle und lädt ausschließlich Fixtures. Das Docker-Image enthält weder die Demo noch die Testdaten.

## Docker-Image

Aus dem Repo-Hauptordner `docker build -t vorverkauf:beta docker`. Für den Betrieb die oben beschriebenen Einstellungen verwenden. Auch bei öffentlicher Auswahl bleibt das Token für das separate Einzelabo Pflicht. Das Image liest beim Start echte Quellen. Die HTML-Adapter interpretieren Uhrzeiten in Europe/Berlin und liefern UTC in der ICS. Die Auswahl filtert nach Verein und Phase. Innerhalb des Sammelfeeds bleibt die UID bei Verschiebungen und Auswahländerungen stabil. Das Einzelabo behält seinen eigenen UID-Namensraum. Bei überlappenden Abos können Termine in der App doppelt erscheinen.

[Unterstützte Quellen und Einschränkungen](../QUELLEN.md) · [Einzelvereinsprofile](../README.md#einzelvereinsprofile-für-docker-und-php)
