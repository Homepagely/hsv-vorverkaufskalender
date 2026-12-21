# Vorverkaufskalender mit Docker

Kleiner eigenständiger Dienst ohne KI, Datenbank oder Kalender-Login. Er liest beim Start und danach einmal pro Woche die öffentliche HSV-Ticketübersicht der Männer (Heim- und Auswärtsspiele). Standardmäßig werden nur explizit datierte Mitgliedervorverkäufe übernommen, nicht Spielbeginn, „Infos folgen“ oder „Hier buchen“. Es gibt keinen Login, Warteschlangenzugriff oder Ticketkauf.

## Coolify / Docker
1. Als eigene Dockerfile-App bereitstellen: in Coolify Build-Strategie **Dockerfile**, Basisverzeichnis `/docker`, Dockerfile `/Dockerfile`, interner Port **8080**, eigene HTTPS-Domain. Für Healthchecks GET `/healthz` statt `/` verwenden. Der Check braucht kein Feed-Token und liefert 200, sobald eine Kalenderdatei bereitliegt, zuvor 503. Eine ältere zwischengespeicherte Datei bleibt nach Abruffehlern verfügbar; für Aktualität die Logs prüfen.
2. FEED_TOKEN als geheimen, URL-sicheren Wert (mindestens 20 Zeichen) setzen, z.B. aus `openssl rand -hex 24`. Nicht ins Repo schreiben. Die URL kann lesen, wer sie kennt.
3. Optional: `CHECK_SECONDS` ändert das Prüfintervall (Standard: 604800 Sekunden, Minimum: 900). Mit `INCLUDE_FREE=1` werden zusätzlich datierte freie Vorverkäufe aufgenommen.
4. Für den letzten erfolgreichen Stand nach Neustarts einen persistenten Ordner /data einhängen und ICS_CACHE=/data/hsv.ics setzen; er muss für UID 10001 schreibbar sein. Ohne Volume liegt die Datei in /tmp.
5. Nach Start per HTTPS auf /<FEED_TOKEN>/hsv.ics prüfen. Ohne korrektes Token antwortet der Dienst 404. Die URL nur mit den gewünschten Abonnenten teilen. Bei Parser-/Netzfehlern bleibt der letzte erfolgreiche Feed erhalten; wenn noch kein Feed erzeugt wurde, antwortet der Dienst mit 503. Logs mit OK und Terminzahlen prüfen. Reverse-Proxy-Access-Logs für den Feed-Pfad nicht öffentlich machen.

## Kalender abonnieren
Den HTTPS-Link als Kalender abonnieren (Google Kalender im Browser: Andere Kalender → Per URL; Apple Kalender: Kalenderabonnement). Nicht als Datei importieren. Abruf der HSV-Seite und Aktualisierung durch die Kalender-App laufen getrennt. Der Client kann verspätet aktualisieren; für einen sofortigen Hinweis bei Veröffentlichung wäre zusätzlich ein Push nötig.

## Lokaler Test
`FEED_TOKEN=lokaler-test-token-12345 python server.py` und dann `curl -fsS http://localhost:8080/lokaler-test-token-12345/hsv.ics`.

Für andere Vereine siehe [Vereinsprofile und Offline-Vorschau](../README.md#weitere-vereine).
