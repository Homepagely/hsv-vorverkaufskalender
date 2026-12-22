# Einen Verein hinzufügen

Der Kalender braucht eine offizielle, ohne Login erreichbare Quelle. Ein PR kann einen oder mehrere Vereine ergänzen. Für jeden Verein bitte eigene Konfiguration und passende Tests hinzufügen. Vorhandene Kalender-IDs und Abo-Adressen bleiben stabil.

1. **Quelle prüfen.** Verlinke die Seite oder den strukturierten Feed und nenne die gesondert ausgewiesenen Verkaufsphasen. Keine Zugangsdaten, keine Umgehung von Sperren und keine automatisierten Ticketaktionen.
2. **Profil anlegen.** In `docker/clubs/<id>.json` eine kurze dauerhafte ID, den Anzeigenamen, die HTTPS-Quelle, einen Adapter und die tatsächlich unterstützten Phasen eintragen. Sind die Quelltermine bereits im [JSON-Format des Projekts](examples/vereinstermine.json), reicht der Adapter `json`. Ein Beispiel:

   ```json
   {
     "id": "beispiel-fc",
     "name": "Beispiel FC",
     "source": "https://example.org/tickettermine.json",
     "adapter": "json",
     "phases": ["member", "general"]
   }
   ```

   Die Werte `member` und `general` schalten die entsprechenden Optionen frei; beide zusammen erlauben auch die Auswahl „Beide“. Der Beispielverein wird nicht ausgeliefert.
3. **Bei HTML das Format abbilden.** Nur wenn kein vorhandener Adapter genau zur Quelle passt: einen kleinen Parser unter `docker/` ergänzen, in `make_adapters` registrieren und im `Dockerfile` aufnehmen. Er liefert Ereignisse mit Phase, Startzeit samt Zeitzone, kurzer Überschrift und Quellenlink. Nutze eine pro Spiel und Phase stabile ID, die sich bei einer Terminverschiebung nicht ändert.
4. **Mit kleinen Testdaten belegen.** Ein positives Beispiel für jede unterstützte Verkaufsphase sowie mindestens einen Fall ohne Datum und einen Anstoß ohne Verkaufsstart. Bei geändertem Seitenaufbau einen Fehler liefern, nicht einen scheinbar gültigen leeren Kalender. Verlosung, Bewerbungsfrist und Warteschlange sind keine Verkaufsstarts. Speichere nur kleine, auf das Datenformat reduzierte Beispiele statt kompletter fremder Seiten.
5. **Offline testen.** Die gleiche Prüfroutine läuft im PR. Aufruf aus dem Repo-Hauptordner:

   ```sh
   python3 docker/test_calendar.py
   python3 docker/test_multi_club.py
   ```

Adressen im Browser sind ausschließlich die in Git geprüften Vereins-IDs; der Dienst akzeptiert keine beliebigen URLs. Quelladressen werden nur im Hintergrund vom Server geladen. Wenn die Quelle kein offizielles JSON im vereinbarten Format liefert, kann ein vertrauenswürdiger vorgeschalteter Job das Format übersetzen; andernfalls ist ein HTML-Adapter nötig.

## PR mit reproduzierbarer Fixture

Kopiere für HTML die Struktur von [BVB-Profil](docker/clubs/bvb.json) und [BVB-Fixture](docker/fixtures/bvb.html). Verwende erfundene Werte in `docker/fixtures/<id>.html` und behalte die relevanten Spalten, Platzhalter und Formatierungen bei. Für JSON siehe [Terminbeispiel](examples/vereinstermine.json). Jede Phase braucht eine eigene unveränderliche Termin-ID.

Ergänze in `docker/test_multi_club.py` eine Testfunktion und rufe sie im Hauptblock auf. Prüfe erwartete Anzahl und Berliner Zeit samt UTC-Offset, doppelte Zeilen, Verschiebung mit gleicher UID, fehlende Uhrzeit, Verlosung, vertauschte Spalten und den letzten guten Cache nach Fehlern. Beschreibe in [QUELLEN.md](QUELLEN.md), welche Wettbewerbe und Phasen zuverlässig erfasst werden. Keine Live-Abrufe in Tests. Bei PHP-Änderungen zusätzlich `php php/test-hsv.php` lokal ausführen. Eröffne den PR mit Quelle, Fixture-Pfad, Grenzen und Testergebnissen.
