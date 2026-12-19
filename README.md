# HSV-Vorverkaufskalender

Abonnierbarer Kalender für den Mitgliedervorverkauf der HSV-Männer (Heim- und Auswärtsspiele). Grundlage ist die öffentliche [HSV-Ticketübersicht](https://www.hsv.de/tickets/ticketinfos). Der Kalender enthält die Starts des Vorverkaufs, nicht die Anstoßzeiten. Keine KI, keine Datenbank, kein Ticketshop-Login und kein Ticketkauf. Unabhängiges Projekt, kein offizielles HSV-Angebot.

## Eine Variante auswählen

| Variante | Geeignet für | Aktualisierung |
| --- | --- | --- |
| [PHP + Cron](php/) | Klassisches PHP-Webhosting, z. B. Hetzner Managed | Ein Wochenjob erzeugt eine statische ICS; kein dauerhafter Prozess |
| [Python + Docker](docker/) | Coolify oder ein eigener Docker-Host | Der Container aktualisiert direkt beim Start und danach wöchentlich; freier Vorverkauf ist optional |

Beide Varianten brauchen ausgehenden HTTPS-Zugriff auf die HSV-Seite. Nur **eine** Variante je Kalender-URL betreiben. Der Quellcode hier ist kein gehosteter Kalender.

## Kalender abonnieren

Nach der Einrichtung die **HTTPS-URL der ICS-Datei** in Apple Kalender als Kalenderabonnement oder in Google Kalender im Browser unter **Weitere Kalender → Per URL** hinzufügen. Nicht einmalig importieren. Der Abruf beim HSV und der Abruf durch die Kalender-App sind getrennt. Kurzfristige Veröffentlichungen können zwischen zwei Wochenläufen liegen; der Kalender ersetzt keine Echtzeitbenachrichtigung.
