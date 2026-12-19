<?php
declare(strict_types=1);

const HSV_SOURCE = 'https://www.hsv.de/tickets/ticketinfos';
const MAX_HTML = 8_000_000;
const SALE_MARKER = '~(?<member>Mitgl\.?\s*[-–]?\s*VVK|Mitglieder\s*[-–]?\s*(?:VVK|Vorverkauf))\s*:?|Freier\s+(?:VVK|Vorverkauf)\s*:?~iu';

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}

require_once __DIR__ . '/club-profile.php';

function clean(string $s): string
{
    return trim(preg_replace('/[\s\x{00A0}]+/u', ' ', $s) ?? '');
}

function year(string $s): int
{
    return (int)$s + (strlen($s) === 2 ? 2000 : 0);
}

function berlinDate(int $y, int $m, int $d, int $h = 0, int $min = 0): ?DateTimeImmutable
{
    if (!checkdate($m, $d, $y) || $h > 23 || $min > 59) {
        return null;
    }
    $label = sprintf('%04d-%02d-%02d %02d:%02d', $y, $m, $d, $h, $min);
    $date = new DateTimeImmutable($label, new DateTimeZone('Europe/Berlin'));
    return $date->format('Y-m-d H:i') === $label ? $date : null;
}

function cellText(DOMXPath $x, DOMNode $cell): string
{
    $parts = [];
    foreach ($x->query('.//text()[not(ancestor::script) and not(ancestor::style)]', $cell) as $node) {
        $parts[] = $node->nodeValue;
    }
    return clean(implode(' ', $parts));
}

function parseHsv(string $html): array
{
    $doc = new DOMDocument();
    $previous = libxml_use_internal_errors(true);
    try {
        $ok = $doc->loadHTML('<?xml encoding="UTF-8">' . $html, LIBXML_NONET);
        if (!$ok) {
            throw new RuntimeException('HSV-HTML konnte nicht gelesen werden.');
        }
    } finally {
        libxml_clear_errors();
        libxml_use_internal_errors($previous);
    }
    $x = new DOMXPath($doc);
    $events = [];
    $matches = 0;
    $unparsed = 0;
    foreach ($x->query('//table//tr[td]') as $row) {
        $cells = [];
        foreach ($x->query('./td', $row) as $cell) {
            $cells[] = cellText($x, $cell);
        }
        if (count($cells) < 5
            || !preg_match('/(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)/', $cells[1], $gameParts)) {
            continue;
        }
        $split = in_array($cells[3], ['-', '–', '—', ':', ''], true);
        $home = $cells[2];
        $away = $cells[$split ? 4 : 3];
        $info = $cells[$split ? 5 : 4] ?? '';
        if ($home === '' || $away === '' || in_array(strtolower($home), ['hsv', 'hamburger sv'], true)
            === in_array(strtolower($away), ['hsv', 'hamburger sv'], true)) {
            continue;
        }
        $y = year($gameParts[3]);
        $game = berlinDate($y, (int)$gameParts[2], (int)$gameParts[1]);
        if ($game === null) {
            continue;
        }
        ++$matches;
        preg_match_all(SALE_MARKER, $info, $markers, PREG_SET_ORDER | PREG_OFFSET_CAPTURE | PREG_UNMATCHED_AS_NULL);
        foreach ($markers as $i => $marker) {
            if ($marker['member'][0] === null) {
                continue;
            }
            $start = $marker[0][1] + strlen($marker[0][0]);
            $limit = $markers[$i+1][0][1] ?? strlen($info);
            $part = substr($info, $start, $limit - $start);
            if (!preg_match('/(?<!\d)(\d{1,2})\s*\.\s*(\d{1,2})\s*\.\s*(?:(\d{4}|\d{2})\s*)?(?:ab|um)\s+(\d{1,2})(?:\s*[:.]\s*(\d{2}))?\s+Uhr\b/iu',
                $part, $saleParts, PREG_UNMATCHED_AS_NULL)) {
                if (preg_match('/\d{1,2}\s*\.\s*\d{1,2}|Uhr/u', $part)) {
                    ++$unparsed;
                }
                continue;
            }
            $saleYear = $saleParts[3] === null ? $y : year($saleParts[3]);
            $saleMonth = (int)$saleParts[2];
            $saleDay = (int)$saleParts[1];
            if ($saleParts[3] === null && sprintf('%02d%02d', $saleMonth, $saleDay) > $game->format('md')) {
                --$saleYear;
            }
            $sale = berlinDate($saleYear, $saleMonth, $saleDay, (int)$saleParts[4], (int)($saleParts[5] ?? 0));
            if ($sale === null || $sale->format('Y-m-d') > $game->format('Y-m-d')
                || $game->diff($sale)->days > 120) {
                ++$unparsed;
                continue;
            }
            $source = HSV_SOURCE;
            foreach ($x->query('.//a[@href]', $row) as $a) {
                $link = $a->getAttribute('href');
                if (preg_match('~^/(?!/)tickets/ticketinfos-[^\s]+$~D', $link)) {
                    $link = 'https://www.hsv.de' . $link;
                }
                if (preg_match('~^https://(?:www\.)?hsv\.de/tickets/ticketinfos-[^[:cntrl:]\s]+$~D', $link)) {
                    $source = $link;
                    break;
                }
            }
            $season = $y - ((int)$game->format('n') < 7 ? 1 : 0);
            $key = implode('|', [(string)$season, strtolower($home), strtolower($away), 'Mitgliedervorverkauf']);
            if (isset($events[$key]) && $events[$key]['start'] != $sale) {
                throw new RuntimeException('Widersprüchliche Startzeiten für ' . $home . ' / ' . $away);
            }
            $events[$key] = ['start' => $sale, 'title' => "$home – $away: Mitgliedervorverkauf", 'source' => $source];
        }
    }
    if ($matches === 0 || $unparsed > 0) {
        throw new RuntimeException("HSV-Datenstruktur prüfen: $matches Spielzeilen, $unparsed nicht lesbare Datumsangaben.");
    }
    return $events;
}

function icsText(string $s): string
{
    return str_replace(["\\", ';', ',', "\r\n", "\n", "\r"], ["\\\\", "\\;", "\\,", "\\n", "\\n", "\\n"], $s);
}

function fold(string $line): string
{
    $parts = [];
    $cur = '';
    foreach (preg_split('//u', $line, -1, PREG_SPLIT_NO_EMPTY) as $ch) {
        if (strlen($cur) + strlen($ch) > 75) {
            $parts[] = $cur;
            $cur = ' ';
        }
        $cur .= $ch;
    }
    $parts[] = $cur;
    return implode("\r\n", $parts);
}

function utcStamp(DateTimeImmutable $d): string
{
    return $d->setTimezone(new DateTimeZone('UTC'))->format('Ymd\THis\Z');
}

function previousEvents(string $old): array
{
    $old = preg_replace("/\r\n[ \t]/", '', $old) ?? '';
    preg_match_all("/BEGIN:VEVENT\r\n(.*?)\r\nEND:VEVENT/s", $old, $matches);
    $events = [];
    foreach ($matches[1] as $entry) {
        $fields = [];
        foreach (explode("\r\n", $entry) as $line) {
            $parts = explode(':', $line, 2);
            if (count($parts) === 2) {
                $fields[$parts[0]] = $parts[1];
            }
        }
        if (isset($fields['UID'])) {
            $events[$fields['UID']] = $fields;
        }
    }
    return $events;
}

function renderCalendar(array $events, DateTimeImmutable $now, string $old = '', ?array $profile = null): string
{
    $lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//HSV Vorverkaufskalender//DE',
        'CALSCALE:GREGORIAN','X-WR-CALNAME:HSV Mitgliedervorverkauf'];
    if ($profile !== null) {
        $lines[2] = 'PRODID:-//Vorverkaufskalender//DE';
        $lines[4] = 'X-WR-CALNAME:' . icsText($profile['name']);
    }
    $past = $now->sub(new DateInterval('P1D'));
    $prev = previousEvents($old);
    uasort($events, fn($a, $b) => [$a['start']->getTimestamp(), $a['title']] <=> [$b['start']->getTimestamp(), $b['title']]);
    foreach ($events as $key => $event) {
        $sale = $event['start'];
        if ($sale < $past) {
            continue;
        }
        $uid = substr(hash('sha256', $key), 0, 32) . ($profile === null ? '@hsv-vorverkauf' : '@vorverkaufskalender');
        $start = utcStamp($sale);
        $title = icsText($event['title']);
        $link = $event['source'];
        $before = $prev[$uid] ?? [];
        $same = $start === ($before['DTSTART'] ?? '') && $title === ($before['SUMMARY'] ?? '') && $link === ($before['URL'] ?? '');
        $stamp = $same ? ($before['DTSTAMP'] ?? utcStamp($now)) : utcStamp($now);
        $seq = $same || $before === [] ? (int)($before['SEQUENCE'] ?? 0) : (int)($before['SEQUENCE'] ?? 0) + 1;
        array_push($lines, 'BEGIN:VEVENT', 'UID:' . $uid, 'DTSTAMP:' . $stamp, 'SEQUENCE:' . $seq,
            'DTSTART:' . $start,'DTEND:' . utcStamp($sale->add(new DateInterval('PT15M'))),
            'SUMMARY:' . $title, 'URL:' . $link, 'TRANSP:TRANSPARENT', 'END:VEVENT');
    }
    $lines[] = 'END:VCALENDAR';
    return implode("\r\n", array_map('fold', $lines)) . "\r\n";
}

function fetchSource(?array $profile = null): string
{
    $curl = curl_init($profile['source'] ?? HSV_SOURCE);
    $body = '';
    curl_setopt_array($curl, [
        CURLOPT_CONNECTTIMEOUT => 10, CURLOPT_TIMEOUT => 25, CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_USERAGENT => 'Vorverkaufskalender/1.0',
        CURLOPT_HTTPHEADER => [$profile === null ? 'Accept: text/html' : 'Accept: application/json'],
        CURLOPT_WRITEFUNCTION => static function ($handle, string $chunk) use (&$body): int {
            if (strlen($body) + strlen($chunk) > MAX_HTML) {
                return 0;
            }
            $body .= $chunk;
            return strlen($chunk);
        },
    ]);
    $result = curl_exec($curl);
    $status = (int)curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
    $type = (string)curl_getinfo($curl, CURLINFO_CONTENT_TYPE);
    $err = curl_error($curl);
    curl_close($curl);
    if ($result === false || $status !== 200 || stripos($type, $profile === null ? 'text/html' : 'application/json') !== 0 || $body === '') {
        throw new RuntimeException("Quellabruf fehlgeschlagen (HTTP $status): $err");
    }
    return $body;
}

function replaceAtomically(string $file, string $content): void
{
    $fileMode = is_file($file) ? (fileperms($file) & 0777) : 0644;
    $tmp = tempnam(dirname($file), '.hsv-');
    if ($tmp === false || dirname($tmp) !== dirname($file)) {
        if (is_string($tmp)) {
            @unlink($tmp);
        }
        throw new RuntimeException('Temporäre Datei konnte nicht im Ausgabeordner angelegt werden.');
    }
    try {
        if (file_put_contents($tmp, $content) !== strlen($content)
            || !chmod($tmp, $fileMode)
            || !rename($tmp, $file)) {
            throw new RuntimeException('Kalenderdatei konnte nicht ersetzt werden.');
        }
    } finally {
        if (is_file($tmp)) {
            @unlink($tmp);
        }
    }
}

function runCli(array $argv): int
{
    if (count($argv) < 2 || count($argv) > 3 || !str_starts_with($argv[1], '/') || !str_ends_with($argv[1], '.ics')) {
        fwrite(STDERR, "Aufruf: php update-hsv.php /absoluter/pfad/kalender.ics [lokale-testdatei]\n");
        return 2;
    }
    $dir = realpath(dirname($argv[1]));
    if ($dir === false || !is_dir($dir)) {
        fwrite(STDERR, "Ausgabeordner fehlt.\n");
        return 2;
    }
    $file = $dir . '/' . basename($argv[1]);
    // Ein privater CLI-Lock, nicht im öffentlichen Ausgabeordner.
    $lock = @fopen(__DIR__ . '/.hsv-update.lock', 'c');
    if ($lock === false) {
        fwrite(STDERR, "Lockdatei konnte nicht geöffnet werden. Skriptordner muss beschreibbar sein.\n");
        return 2;
    }
    try {
        if (!flock($lock, LOCK_EX | LOCK_NB)) {
            throw new RuntimeException('Aktualisierung läuft bereits.');
        }
        $profile = loadClubProfile(getenv('CLUB_PROFILE') ?: null);
        $html = isset($argv[2]) ? @file_get_contents($argv[2], false, null, 0, MAX_HTML+1) : fetchSource($profile);
        if (!is_string($html) || strlen($html) > MAX_HTML) {
            throw new RuntimeException('Testdatei nicht lesbar oder zu groß.');
        }
        $events = $profile === null ? parseHsv($html) : parseClubJson($html, $profile);
        $old = is_file($file) ? file_get_contents($file) : '';
        if (!is_string($old)) {
            throw new RuntimeException('Bestehender Feed nicht lesbar.');
        }
        $now = new DateTimeImmutable('now', new DateTimeZone('UTC'));
        $new = renderCalendar($events, $now, $old, $profile);
        $count = substr_count($new, "BEGIN:VEVENT\r\n");
        // Keine kommenden Termine still verlieren, wenn die Datumszeilen plötzlich verschwinden.
        if ($count === 0 && $old !== '') {
            foreach (previousEvents($old) as $previous) {
                if (($previous['DTSTART'] ?? '') > utcStamp($now)) {
                    throw new RuntimeException('Quelle ohne kommende Termine; letzte Ausgabe beibehalten, Seite prüfen.');
                }
            }
        }
        if ($new !== $old) {
            replaceAtomically($file, $new);
        }
        printf("%s | %d Termine | %s\n", $now->format(DATE_ATOM), $count, $new === $old ? 'unverändert' : 'aktualisiert');
        return 0;
    } catch (Throwable $e) {
        fwrite(STDERR, 'Kalender nicht aktualisiert: ' . $e->getMessage() . "\n");
        return 1;
    } finally {
        fclose($lock);
    }
}

if (realpath($argv[0] ?? '') === __FILE__) {
    exit(runCli($argv));
}
