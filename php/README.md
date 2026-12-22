# HSV-Mitgliedervorverkauf als Kalender (PHP/konsoleH)

Der Cronjob liest die öffentliche [HSV-Ticketübersicht der Männer](https://www.hsv.de/tickets/ticketinfos). Der Kalender enthält nur Mitgliedervorverkäufe mit ausdrücklich genanntem Datum und Uhrzeit. Freier Verkauf, Anstoß, „Infos folgen“ oder „Hier buchen“ werden nicht als Termin behandelt. Ausgabe ist eine statische ICS; kein KI-Abo, keine Datenbank, kein Ticketshop-Login.

## Unterschiede zur Docker-Beta

Pro Cronjob entsteht ein einzelner Mitgliederkalender für den HSV oder ein eigenes JSON-Profil über `CLUB_PROFILE`. Die PHP-Variante bietet keine Mehrfachauswahl, keine freie Verkaufsphase und keine HTML-Parser für Hertha oder Dortmund. Die Profile in `docker/clubs/` sind für die Docker-Auswahl bestimmt. HSV-Zeiten gelten in Europe/Berlin, die Ausgabe ist UTC.

## Einrichten
1. Auf dem Webhosting PHP 8.x mit Erweiterungen **DOM** und **cURL** prüfen. `update-hsv.php` und `club-profile.php` zusammen in einen **beschreibbaren privaten Ordner außerhalb des Webroots** legen; dort legt es seinen Lock an. Statische ICS später in einen **eigenen öffentlichen Ordner** unter einer HTTPS-URL legen. Ein optionaler langer zufälliger Ordnername macht den Link weniger leicht auffindbar, ist aber keine Zugriffskontrolle.
2. Ersten Lauf per SSH oder im Hosting einmalig auslösen. Beispiel, Pfade ersetzen:
   ```sh
   /usr/bin/php /ABS/PRIVAT/hsv/update-hsv.php /ABS/WEBROOT/kalender/DATEINAME.ics
   ```
   Der Ausgabeordner muss bereits existieren. Nicht die PHP-Datei oder den internen Ordner öffentlich freigeben. Nur die fertige ICS im Freigabeordner ablegen. Optional die Datei `feed.htaccess.example` als Hinweis für die Apache-Konfiguration verwenden; vorhandene `.htaccess` nicht überschreiben.
3. Den gleichen Befehl [in konsoleH als Cronjob](https://docs.hetzner.com/managed/administration-on-konsoleh/cronmanager/) hinterlegen, z. B. montags um 08:00 Uhr (Zeitzone der Umgebung prüfen). Nicht zusätzlich einen zweiten Job per SSH einrichten. PHP-Pfad und tatsächlichen Hosting-User prüfen. Fehlermeldungen an deine Admin-Adresse konfigurieren.
4. Über HTTPS prüfen, dass genau der Feed mit `BEGIN:VCALENDAR` und dem Kalenderinhalt erreichbar ist. Abonnenten fügen die **URL** einmal zu ihrem Kalender hinzu, statt die Datei einmalig zu importieren. Abruf der Website und Kalender-Aktualisierung sind getrennt. Der Client kann zeitversetzt aktualisieren.

Fehler beim Abruf/Parsing überschreiben keinen bestehenden Kalender. Der CLI-Exitcode ist dann ungleich null, sodass der Cronjob Fehler melden kann. Bei unveränderten Daten bleibt die Datei unverändert. Geänderte Starts behalten eine stabile UID und erhöhen SEQUENCE.

## Tests
`php test-hsv.php` prüft Mitgliedervorverkauf, Jahreswechsel, Sommerzeit, stabile UID und Layoutfehler. Optional `php test-hsv.php /ABS/HSV-Seite.html`. Auch das CLI akzeptiert eine **lokale** Testdatei als drittes Argument: im HSV-Modus HTML und mit `CLUB_PROFILE` das passende Termin-JSON. Immer einen separaten Testpfad für die ICS nutzen. Diesen Parameter nicht im Cronjob setzen.

Für andere Vereine siehe [Vereinsprofile](../README.md#einzelvereinsprofile-für-docker-und-php).
