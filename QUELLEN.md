# Geprüfte Vereinsquellen der Beta

Stand 22.12.2026. Nur ausdrücklich genannte Startzeiten pro Verkaufsart übernehmen. Die folgenden Grenzen gelten für die geprüften Seiten.

| Verein und offizielle Quelle | Entscheidung |
| --- | --- |
| [Borussia Dortmund](https://www.bvb.de/de/de/tickets/ticket-informationen/vorverkaufstermine.html) | In Docker als `bvb`. Die HTML-Tabelle trennt Anstoß, Mitglieder und freien Verkauf. Nur Bundesliga mit datiertem Spiel und H/A-Kennung. Saison, Gegner, Heimrecht und Phase ergeben eine stabile ID. Bei „tba“ als Spieldatum fehlt der Saisonbezug. Pokal und internationale Wettbewerbe können mehrere Begegnungen mit gleicher Paarung haben. Daher bleiben diese Zeilen außen vor. Keine Ableitung aus üblichen Vorlaufzeiten. |
| [FC St. Pauli](https://leichtesprache.fcstpauli.com/de-de/mitgliedervorverkauf) | Die zugängliche Vereinsseite erklärt Vorkaufsrecht und Hotline. Die Hauptseite war für die Recherche gesperrt. Keine verifizierte Terminliste mit Verkaufsart und Startzeit. |
| [FC Bayern München](https://fcbayern.com/de/tickets/status-ticketing) | Bearbeitungsstände, Anfragen, Verlosungen und Zweitmarkt sind keine eindeutigen Erstverkaufsstarts. |
| [Borussia Mönchengladbach](https://www.borussia.de/news/vorverkauf-fuer-bmgksc-startet-am-mittwoch) | Einzelmeldung mit verschobenen Phasen, ursprünglichen und neuen Zeiten im Fließtext. Keine belastbare wiederkehrende Tabellenstruktur nachgewiesen. |

Die bestehenden Profile nutzen die [HSV-Ticketinfos](https://www.hsv.de/tickets/ticketinfos) und [Herthas Tageskarten-Termine](https://www.herthabsc.com/de/tickets/tageskarten-termine). Alle HTML-Zeiten gelten in Europe/Berlin. Die ICS speichert UTC. Der BVB-Adapter verwirft den gesamten Abruf bei unbekanntem Verkaufsformat oder widersprüchlichen Zeiten. Bei ausschließlich offenen Spielterminen kann deshalb bis zum ersten gültigen Stand HTTP 503 auftreten.
