<?php
declare(strict_types=1);

require __DIR__ . '/update-hsv.php';
function must(bool $ok, string $test): void
{
    if (!$ok) {
        throw new RuntimeException("Test fehlgeschlagen: $test");
    }
}
function fixture(string $info, string $match = 'Sa., 02.01.27, 15.30 Uhr'): string
{
    return '<table><tr><td>Bundesliga</td><td>' . $match . '</td><td>HSV</td><td>–</td>'
        . '<td>Werder Bremen</td><td>' . $info . '</td><td></td></tr></table>';
}
$now = new DateTimeImmutable('2026-12-17T00:00:00Z');
$first = parseHsv(fixture('Mitgl.-VVK:<br>19.12. ab 10 Uhr<br>Freier VVK: 21.12. ab 12:30 Uhr'));
$firstIcs = renderCalendar($first, $now);
must(count($first) === 1, 'nur Mitgliedervorverkauf');
must(str_contains($firstIcs, 'DTSTART:20261219T090000Z'), 'Dezember/Januar und Zeitzone');
must(!str_contains($firstIcs, '20261221'), 'Freier Vorverkauf ignoriert');
must(renderCalendar($first, $now->modify('+1 day'), $firstIcs) === $firstIcs, 'unveränderte Datei');

$moved = parseHsv(fixture('Mitgliedervorverkauf: 20.12. ab 11:30 Uhr'));
$movedIcs = renderCalendar($moved, $now->modify('+1 hour'), $firstIcs);
must(str_contains($movedIcs, 'DTSTART:20261220T103000Z') && str_contains($movedIcs, 'SEQUENCE:1'), 'Neuer Terminstand');
must(array_keys(previousEvents($firstIcs)) === array_keys(previousEvents($movedIcs)), 'UID bleibt stabil');
must(parseHsv(fixture('Infos folgen')) === [], 'offene Termine ignoriert');
must(parseHsv(fixture('Mitgl.-VVK: Hier buchen')) === [], 'Buchungslink ist kein Datum');
$summer = parseHsv(fixture('Mitgl.-VVK: 05.07. um 10 Uhr', '19.07.27, 15.30 Uhr'));
must(str_contains(renderCalendar($summer, $now), 'DTSTART:20270705T080000Z'), 'Sommerzeit');
must(max(array_map('strlen', explode("\r\n", $firstIcs))) <= 75, 'iCalendar Zeilenformat');

try {
    parseHsv('<html><body>Ausfall</body></html>');
    must(false, 'wartende Website ablehnen');
} catch (RuntimeException $e) {
    must(str_starts_with($e->getMessage(), 'HSV-Datenstruktur'), 'Wartungsseite erkannt');
}
$bad = fixture('Mitgl.-VVK: 24.12. ab 27 Uhr');
try {
    parseHsv($bad);
    must(false, 'ungültige Zeit ablehnen');
} catch (RuntimeException $e) {
    must(str_starts_with($e->getMessage(), 'HSV-Datenstruktur'), 'Ungültige Zeit erkannt');
}
echo "Fixture-Tests bestanden\n";
if (isset($argv[1])) {
    $html = file_get_contents($argv[1]);
    $e = parseHsv($html);
    if (isset($argv[2])) {
        must(count($e) === (int)$argv[2], 'Erwartete Anzahl aus HSV-HTML');
    }
    printf("HSV-HTML: %d datierte Mitgliedervorverkäufe\n", count($e));
    foreach ($e as $event) {
        printf("%s %s\n", $event['start']->format('d.m.Y H:i T'), $event['title']);
    }
}

$examples = dirname(__DIR__) . '/examples';
$profile = loadClubProfile($examples . '/verein.profile.json');
$fixture = json_decode(file_get_contents($examples . '/vereinstermine.json'), true, 32, JSON_THROW_ON_ERROR);
$custom = parseClubJson(json_encode($fixture, JSON_THROW_ON_ERROR), $profile);
$output = renderCalendar($custom, $now, '', $profile);
must(count($custom) === 1 && str_contains($output, 'DTSTART:20270112T090000Z'), 'nur Mitgliedertermin mit richtiger Zeitzone');
must(str_contains($output, 'X-WR-CALNAME:Beispiel FC') && !str_contains($output, 'Freier Vorverkauf'), 'Vereinsname und Filter');
$fixture['events'][0]['starts_at'] = '2027-01-13T10:00:00+01:00';
$moved = renderCalendar(parseClubJson(json_encode($fixture, JSON_THROW_ON_ERROR), $profile), $now, $output, $profile);
must(array_keys(previousEvents($output)) === array_keys(previousEvents($moved)) && str_contains($moved, 'SEQUENCE:1'), 'Vereinstermin aktualisiert statt dupliziert');
$fixture['events'][0]['starts_at'] = '2027-01-13T10:00:00';
try {
    parseClubJson(json_encode($fixture, JSON_THROW_ON_ERROR), $profile);
    must(false, 'Vereinstermin ohne UTC-Offset ablehnen');
} catch (RuntimeException $error) {
    must(str_contains($error->getMessage(), 'UTC-Offset'), 'Fehlender UTC-Offset erkannt');
}
echo "Vereinsprofil-Tests bestanden\n";
