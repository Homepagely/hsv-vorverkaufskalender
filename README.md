# Vorverkaufskalender

Abonnierbarer Kalender für den Mitgliedervorverkauf. Ohne Konfiguration nutzt er die öffentliche [HSV-Ticketübersicht](https://www.hsv.de/tickets/ticketinfos) für die HSV-Männer (Heim- und Auswärtsspiele). Der Kalender enthält die Starts des Vorverkaufs, nicht die Anstoßzeiten. Keine KI, keine Datenbank, kein Ticketshop-Login und kein Ticketkauf. Unabhängiges Projekt, kein offizielles HSV-Angebot.

## Eine Variante auswählen

| Variante | Geeignet für | Aktualisierung |
| --- | --- | --- |
| [PHP + Cron](php/) | Klassisches PHP-Webhosting, z. B. Hetzner Managed | Ein Wochenjob erzeugt eine statische ICS; kein dauerhafter Prozess |
| [Python + Docker](docker/) | Coolify oder ein eigener Docker-Host | Der Container aktualisiert direkt beim Start und danach wöchentlich; freier Vorverkauf ist optional |

Beide Varianten brauchen ausgehenden HTTPS-Zugriff auf die jeweilige Datenquelle. Nur **eine** Variante je Kalender-URL betreiben. Der Quellcode hier ist kein gehosteter Kalender.

## Welche Vereine werden unterstützt?

| Verein | Datenquelle | Status |
| --- | --- | --- |
| Hamburger SV (Männer) | Öffentliche HSV-Ticketübersicht | Direkt im Projekt enthalten |
| Weitere Vereine | Eigenes Vereinsprofil mit einer ausdrücklich gepflegten JSON-Terminquelle | Konfigurierbar; keine automatische Erkennung und keine weiteren produktiven Quellen enthalten |

Beispiel FC ist ein fiktiver Testverein. Bei mehreren Vereinen werden mehrere getrennte Feed-URLs abonniert; es gibt keinen zentralen Sammelfeed.

## Weitere Vereine

Mit `CLUB_PROFILE` kann jede Variante statt des HSV ein eigenes Vereinsprofil laden. [Beispielprofil](examples/verein.profile.json) und [Terminformat](examples/vereinstermine.json) sind für beide Versionen gleich. Die Beispiel-URLs sind Platzhalter.

1. Eine verlässliche Quelle für den Mitgliedervorverkauf des Vereins wählen. Liefert der Verein nur HTML, muss ein eigener Parser oder ein vorgeschalteter Job (z. B. n8n) die Daten ins Beispiel-JSON übersetzen. Die HSV-Erkennung kann nicht beliebige Websites auslesen.
2. Das JSON per HTTPS mit `Content-Type: application/json` bereitstellen. Für Termine die stabile `id` auch bei Änderungen behalten und `starts_at` mit Uhrzeit und UTC-Offset angeben. Nur `kind: member_presale` landet im generischen Feed. `general_sale` und `kickoff` werden ignoriert. Für ein noch nicht veröffentlichtes Datum keinen Termin raten.
3. Pro Verein eine eindeutige Profil-ID und eigene Kalender-URL verwenden. Mit **PHP** einen Cronjob je Verein anlegen und z. B. `CLUB_PROFILE=/ABS/PRIVAT/verein.json /usr/bin/php /ABS/PRIVAT/update-hsv.php /ABS/WEBROOT/verein/vorverkauf.ics` ausführen. `club-profile.php` muss neben dem Skript liegen. Mit **Docker** je Verein eine Instanz starten, die Profil-Datei schreibgeschützt mounten und `CLUB_PROFILE` auf diesen Containerpfad setzen. Der Feed liegt dann unter `/<FEED_TOKEN>/<vereins-id>.ics`. Bei persistenten Caches je Verein einen eigenen Ordner bzw. Dateinamen verwenden.
4. Quelle und erzeugten Feed vor dem Teilen prüfen. Die Quelle muss direkt HTTP 200 liefern; Weiterleitungen werden nicht verfolgt. Profile sind Serverkonfiguration, keine öffentlichen Uploads oder URL-Parameter.

### Ein Profil ohne Hosting testen

Python 3.10+ genügt; keine Drittanbieterpakete und kein Netzwerkzugriff nötig.

```sh
python3 docker/preview_club.py examples/verein.profile.json examples/vereinstermine.json \
  --as-of 2027-01-01T00:00:00Z > beispiel-fc.ics
```

Der Export enthält genau einen Mitgliedervorverkauf. Das Datum bei `--as-of` dient nur der reproduzierbaren Vorschau der festen Testdaten. Für eigene künftige Termine kann es entfallen. `python3 docker/test_calendar.py` prüft zusätzlich die getrennten Kalender-IDs und den Docker-HTTP-Feed. Beim Teilen ausschließlich die abonnierbare Produktions-URL verwenden, nicht die hier erzeugte Beispiel-Datei.

## Kalender abonnieren

Nach der Einrichtung die **HTTPS-URL der ICS-Datei** in Apple Kalender als Kalenderabonnement oder in Google Kalender im Browser unter **Weitere Kalender → Per URL** hinzufügen. Nicht einmalig importieren. Der Abruf beim HSV und der Abruf durch die Kalender-App sind getrennt. Kurzfristige Veröffentlichungen können zwischen zwei Wochenläufen liegen; der Kalender ersetzt keine Echtzeitbenachrichtigung.
