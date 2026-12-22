# Vorverkaufskalender

Abonnierbarer Kalender für Ticketvorverkäufe. Ohne zusätzlich aktivierte Vereinsauswahl nutzt er die öffentliche [HSV-Ticketübersicht](https://www.hsv.de/tickets/ticketinfos) für die HSV-Männer (Heim- und Auswärtsspiele). Der Kalender enthält die Starts des Vorverkaufs, nicht die Anstoßzeiten. Keine KI, keine Datenbank, kein Ticketshop-Login und kein Ticketkauf. Unabhängiges Projekt, kein offizielles HSV-Angebot.

## Eine Variante auswählen

| Variante | Geeignet für | Aktualisierung |
| --- | --- | --- |
| [PHP + Cron](php/) | Klassisches PHP-Webhosting, z. B. Hetzner Managed | Ein Wochenjob erzeugt eine statische ICS; kein dauerhafter Prozess |
| [Python + Docker](docker/) | Coolify oder ein eigener Docker-Host | Einzelabo wie bisher; optional tägliche Aktualisierung für die Mehrvereinsauswahl |

Beide Varianten brauchen ausgehenden HTTPS-Zugriff auf die jeweilige Datenquelle. Das Repository selbst stellt keinen laufenden Kalender bereit. Nur **eine** Variante je Kalender-URL betreiben. Der Quellcode hier ist kein gehosteter Kalender.

## Welche Vereine werden unterstützt?

| Verein | Datenquelle | Status |
| --- | --- | --- |
| Hamburger SV (Männer) | Öffentliche HSV-Ticketübersicht | Direkt im Projekt enthalten |
| Hertha BSC (Männer, Heimspiele der Liga) | [Tageskarten-Termine](https://www.herthabsc.com/de/tickets/tageskarten-termine) | In der optionalen Docker-Vereinsauswahl enthalten |
| Borussia Dortmund (Bundesliga, datierte Heim- und Auswärtsspiele) | [Vorverkaufstermine](https://www.bvb.de/de/de/tickets/ticket-informationen/vorverkaufstermine.html) | Docker-Vereinsauswahl (Beta) |
| Weitere Vereine | Verlässliche öffentliche Quelle | Per [Pull Request ergänzbar](CONTRIBUTING.md) |

## Beta offline ausprobieren

Im Repo-Hauptordner mit Python und Zeitzonendaten `python3 docker/demo.py` starten und [die lokale Auswahl öffnen](http://127.0.0.1:8765/auswahl/). Alle drei Vereine mit „Beide“ ergeben acht Demo-Termine. Nur feste Fixtures mit Stand 21.12.2026, keine externen Abrufe. Mit Strg+C beenden. [Quellenprüfung und Grenzen](QUELLEN.md).

## Vereinsauswahl: ein Link für mehrere Vereine

In der Docker-Version kann der Betreiber die [Vereinsauswahl aktivieren](docker/README.md#optionale-vereinsauswahl). Auf `/auswahl/` wählst du pro Verein nur Mitglieder, nur freien Verkauf oder beide Phasen. Der erzeugte ICS-Link abonniert alle gewählten Termine. Öffentlicher Verkauf erscheint nur, wenn der Verein einen konkreten Start mit Uhrzeit nennt. Der Link enthält nur die Vereins- und Phasenauswahl, keine Zugangsdaten.

Das bisherige HSV-Abo bleibt unverändert. PHP/Cron erzeugt je Installation eine einzelne statische ICS nur für Mitglieder. Die eingebauten Hertha- und BVB-Parser, der freie Verkauf und die öffentliche Auswahl sind ausschließlich in Docker verfügbar. Beispiel FC ist ein fiktiver Testverein.

## Einzelvereinsprofile für Docker und PHP

Mit `CLUB_PROFILE` kann jede Variante statt des HSV ein eigenes Vereinsprofil laden. [Beispielprofil](examples/verein.profile.json) und [Terminformat](examples/vereinstermine.json) sind für beide Versionen gleich. Die Beispiel-URLs sind Platzhalter.

1. Eine verlässliche Quelle für den Mitgliedervorverkauf des Vereins wählen. Liefert der Verein nur HTML, muss ein eigener Parser oder ein vorgeschalteter Job (z. B. n8n) die Daten ins Beispiel-JSON übersetzen. Die HSV-Erkennung kann nicht beliebige Websites auslesen.
2. Das JSON per HTTPS mit `Content-Type: application/json` bereitstellen. Für Termine die stabile `id` auch bei Änderungen behalten und `starts_at` mit Uhrzeit und UTC-Offset angeben. Nur `kind: member_presale` landet in dieser älteren Einzelvereinsvariante. `general_sale` und `kickoff` werden ignoriert. Für ein noch nicht veröffentlichtes Datum keinen Termin raten.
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
