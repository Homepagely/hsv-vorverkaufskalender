<?php
declare(strict_types=1);

function profileHttps(mixed $value): string
{
    if (!is_string($value) || preg_match('/[\s\x00-\x1f\x7f]/u', $value)) {
        throw new RuntimeException('Eine gültige HTTPS-URL ist erforderlich.');
    }
    $url = parse_url($value);
    if (!$url || ($url['scheme'] ?? '') !== 'https' || empty($url['host']) || isset($url['user']) || isset($url['pass'])) {
        throw new RuntimeException('Eine gültige HTTPS-URL ohne Zugangsdaten ist erforderlich.');
    }
    return $value;
}
function profileTitle(mixed $value): string
{
    if (!is_string($value) || trim($value) === '' || preg_match('/[\x00-\x1f\x7f]/u', $value) || preg_match('/^.{161}/u', $value)) {
        throw new RuntimeException('Ungültiger Titel.');
    }
    return trim($value);
}
function loadClubProfile(?string $path): ?array
{
    if ($path === null || $path === '') {
        return null;
    }
    $raw = @file_get_contents($path, false, null, 0, 32769);
    if ($raw === false || strlen($raw) > 32768) {
        throw new RuntimeException('Vereinsprofil nicht lesbar oder zu groß.');
    }
    $data = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
    $id = $data['id'] ?? null;
    if (($data['adapter'] ?? '') !== 'json' || !is_string($id) || !preg_match('/^[a-z0-9][a-z0-9-]{0,62}$/D', $id) || $id === 'hsv') {
        throw new RuntimeException('Ungültiges Vereinsprofil (Adapter json, eindeutige ID außer hsv).');
    }
    return ['id' => $id, 'name' => profileTitle($data['name'] ?? null), 'source' => profileHttps($data['source'] ?? null)];
}
function parseClubJson(string $body, array $profile): array
{
    $data = json_decode($body, false, 32, JSON_THROW_ON_ERROR);
    if (!is_object($data) || !is_array($data->events ?? null) || count($data->events) > 1000) {
        throw new RuntimeException('Unerwartetes JSON-Format (events).');
    }
    $events = $seen = [];
    foreach ($data->events as $entry) {
        $id = $entry->id ?? null;
        if (!is_string($id) || !preg_match('/^[A-Za-z0-9_.-]{1,100}$/D', $id) || isset($seen[$id])) {
            throw new RuntimeException('Fehlende oder doppelte Termin-ID.');
        }
        $seen[$id] = true;
        $kind = $entry->kind ?? null;
        if (!in_array($kind, ['member_presale', 'general_sale', 'kickoff'], true)) {
            throw new RuntimeException('Unbekannte Terminart.');
        }
        if ($kind !== 'member_presale') {
            continue;
        }
        $stamp = $entry->starts_at ?? null;
        if (!is_string($stamp) || !preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$/D', $stamp)) {
            throw new RuntimeException('Termin braucht Datum, Uhrzeit und UTC-Offset.');
        }
        $start = DateTimeImmutable::createFromFormat('!Y-m-d\TH:i:sP', $stamp);
        $issues = DateTimeImmutable::getLastErrors();
        if (!$start || $issues || $start->format('Y-m-d\TH:i:sP') !== str_replace('Z', '+00:00', $stamp)) {
            throw new RuntimeException('Ungültiges Datum bzw. ungültiger UTC-Offset.');
        }
        $events[$profile['id'] . '|' . $id] = [
            'start' => $start,
            'title' => profileTitle($entry->title ?? null),
            'source' => profileHttps($entry->url ?? $profile['source']),
        ];
    }
    return $events;
}
