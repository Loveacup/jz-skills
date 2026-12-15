#!/usr/bin/env python3
"""iCloud CalDAV and managed attachments. No persistent credentials or raw ICS output."""
import argparse
import base64
import hashlib
import http.client
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urljoin, urlsplit, urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.dont_write_bytecode = True
from calendar_config import Failure, MISSING, load, timezone as parse_zone

LOCAL = {'127.0.0.1', 'localhost'}
LIMIT = 20 * 1024 * 1024
D = '{DAV:}'
C = '{urn:ietf:params:xml:ns:caldav}'
NS = 'xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"'
IO_ERRORS = (OSError, http.client.HTTPException)


def require(ok, reason='invalid_data'):
    if not ok:
        raise Failure(reason)


def credentials(args):
    if args.credentials_stdin:
        raw = json.load(sys.stdin)
    elif args.from_sops:
        raw = json.loads(subprocess.check_output(
            ['sops', '-d', '--output-type', 'json', args.config.encrypted_path(args.sops_file)],
            stderr=subprocess.DEVNULL, timeout=15))
    else:
        raw = os.environ
    user = raw.get('ICLOUD_CALDAV_USERNAME')
    secret = raw.get('ICLOUD_CALDAV_APP_PASSWORD')
    if args.credentials_stdin:
        user = user or raw.get('username')
        secret = secret or raw.get('app_password') or raw.get('password')
    require(isinstance(user, str) and user and ':' not in user and isinstance(secret, str) and secret,
            'credentials_required')
    return user, secret


def checked(url, local=False, download=False):
    require(url and url.isascii() and not re.search(r'[\x00-\x20\x7f\\#]', url), 'unsafe_url')
    p = urlsplit(url)
    host = p.hostname or ''
    require(re.fullmatch(r'[A-Za-z0-9.-]+(?::[0-9]{1,5})?', p.netloc) and
            all(re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', s) for s in host.split('.')),
            'unsafe_host')
    port = p.port if p.port is not None else (443 if p.scheme == 'https' else 80)
    if local:
        require(host in LOCAL and p.scheme in ('http', 'https') and port > 0, 'loopback_only')
        return (p.scheme, host, port), True
    trusted = bool(re.fullmatch(r'(?:p[0-9]+-)?caldav\.icloud\.com', host))
    cdn = download and host.endswith(('.icloud-content.com', '.icloud.com', '.apple.com'))
    require(p.scheme == 'https' and ((trusted and port in (443, 8443)) or (cdn and port == 443)), 'unsafe_origin')
    return (p.scheme, host, port), trusted


def safe_path(path):
    if not re.fullmatch(r'[a-zA-Z0-9_./~@%-]+', path) or '//' in path or {'.', '..'}.intersection(path.split('/')):
        return False
    if '%' not in path:
        return True
    if re.search(r'%(?![a-fA-F0-9]{2})|%2e', path, re.I):
        return False
    try:
        decoded = unquote(path, errors='strict')
    except UnicodeDecodeError:
        return False
    return decoded.count('/') == path.count('/') and not re.search(r'[%?#\\\x00-\x1f\x7f-\x9f]', decoded)


def dav_path(url):
    require(not url.startswith('//') and not re.search(r'[?#\\\x00-\x20\x7f]', url), 'unsafe_path')
    path = urlsplit(url).path
    require(path.startswith('/') and safe_path(path), 'unsafe_path')
    return path


def canonical_url(url):
    p = urlsplit(url)
    if p.port is not None and p.port == {'https': 443, 'http': 80}.get(p.scheme):
        return p._replace(netloc=p.netloc.rsplit(':', 1)[0]).geturl()
    return url


def resolve(base, href, *, download=False):
    require(href and not re.search(r'[\x00-\x20\x7f\\#]', href), 'unsafe_href')
    path = urlsplit(href).path
    if download:
        require(not {'.', '..'}.intersection(path.split('/')), 'unsafe_href')
    else:
        require(not href.startswith('//') and '?' not in href and safe_path(path), 'unsafe_href')
    return canonical_url(urljoin(base, href))


class Client:
    def __init__(self, args, login):
        self.allowed = args.config.calendars
        self.zone = args.zone
        self.local = args.allow_insecure_localhost
        self.timeout = args.timeout
        checked(args.server, self.local)
        dav_path(args.server)
        self.root = canonical_url(args.server)
        self.auth = 'Basic ' + base64.b64encode(':'.join(login).encode()).decode()

    def request(self, method, url, body=None, headers=None, *, download=False, redirects=False):
        auth = not (download and self.local) or checked(url, True)[0] == checked(self.root, True)[0]
        for hop in range(6):
            origin, trusted = checked(url, self.local, download)
            scheme, host, port = origin
            conn_type = http.client.HTTPSConnection if scheme == 'https' else http.client.HTTPConnection
            conn = conn_type(host, port, timeout=self.timeout)
            hdr = dict(headers or {})
            if auth and trusted:
                hdr['Authorization'] = self.auth
            p = urlsplit(url)
            try:
                conn.request(method, (p.path or '/') + ('?' + p.query if p.query else ''), body, hdr)
                r = conn.getresponse()
                limit = LIMIT if download else 32 * 1024 * 1024
                data = r.read(limit + 1)
                require(len(data) <= limit, 'response_too_large')
                if r.length:
                    raise http.client.IncompleteRead(data)
            finally:
                conn.close()
            if r.status not in (301, 302, 303, 307, 308):
                return r.status, r.headers, data, url
            require((redirects or download) and method in ('GET', 'PROPFIND') and hop < 5, 'redirect_refused')
            url = resolve(url, r.getheader('Location'), download=download)
            next_origin, _ = checked(url, self.local, download)
            auth = auth and next_origin == origin
            if not download:
                dav_path(url)

    def multi(self, url, props, depth=0, report=False, redirects=False, collections=False):
        method = 'REPORT' if report else 'PROPFIND'
        xml = props if report else f'<d:propfind {NS}><d:prop>{props}</d:prop></d:propfind>'
        status, _, body, base = self.request(method, url, xml.encode(),
            {'Depth': str(depth), 'Content-Type': 'application/xml; charset=utf-8'}, redirects=redirects)
        require(status == 207 and b'<!DOCTYPE' not in body.upper(), 'discovery_or_query_failed')
        tree = ET.fromstring(body)
        require(tree.tag == D + 'multistatus')
        rows = {}
        for row in tree.findall(D + 'response'):
            props = {}
            for part in row.findall(D + 'propstat'):
                if ' 200 ' in (part.findtext(D + 'status') or '') + ' ':
                    for prop in single(part, D + 'prop'):
                        require(prop.tag not in props, 'duplicate_property')
                        props[prop.tag] = prop
            if collections:
                kind = props.get(D + 'resourcetype')
                name = props.get(D + 'displayname')
                if kind is None or kind.find(C + 'calendar') is None or name is None or not name.text:
                    continue
                if self.allowed and name.text not in self.allowed:
                    continue
            require(props, 'incomplete_response')
            try:
                href = resolve(base, single(row, D + 'href').text)
                dav_path(href)
                if collections:
                    require(href.startswith(base) and re.fullmatch(r'[^/]+/', href[len(base):]), 'foreign_calendar')
                require(checked(href, self.local)[0] == checked(base, self.local)[0], 'ambiguous_href')
            except (Failure, ValueError):
                if collections and not self.allowed:
                    continue
                raise
            require(href not in rows, 'ambiguous_href')
            rows[href] = props
        return base, rows

    def pointer(self, url, tag, xml):
        base, rows = self.multi(url, xml, redirects=True)
        require(len(rows) == 1 and base in rows, 'ambiguous_discovery')
        result = resolve(base, single(rows[base][tag], D + 'href').text)
        checked(result, self.local)
        require(dav_path(result).endswith('/'))
        return result

    def discover(self):
        principal = self.pointer(self.root, D + 'current-user-principal', '<d:current-user-principal/>')
        home = self.pointer(principal, C + 'calendar-home-set', '<c:calendar-home-set/>')
        status, headers, _, _ = self.request('OPTIONS', home)
        require(200 <= status < 300, 'options_failed')
        self.managed = 'calendar-managed-attachments' in re.split(r'[,\s]+', ','.join(headers.get_all('DAV', [])))
        _, rows = self.multi(home, '<d:displayname/><d:resourcetype/><d:current-user-privilege-set/>', 1, collections=True)
        self.calendars = {}
        for href, props in rows.items():
            name = props[D + 'displayname'].text
            priv = props.get(D + 'current-user-privilege-set')
            rights = None if priv is None else {x.tag for p in priv.findall(D + 'privilege') for x in p}
            self.calendars.setdefault(name, []).append((href, rights))
        return {'calendars': sorted(self.calendars), 'managed_attachments': self.managed}

    def select(self, name, cmd):
        found = self.calendars.get(name, [])
        require(name in self.allowed and len(found) == 1, 'calendar_missing_or_ambiguous')
        self.calendar, rights = found[0]
        if rights is not None and cmd not in ('list', 'event-get', 'attach-verify'):
            need = {'event-create': 'bind', 'event-delete': 'unbind'}.get(cmd, 'write-content')
            require(rights.intersection({D + 'all', D + 'write', D + need}), 'read_only')

    def resource(self, name):
        require(name.endswith('.ics') and len(name) > 4 and not name.startswith('.') and '/' not in name and safe_path(name), 'invalid_resource')
        return self.calendar + name

    def query(self, start, end):
        xml = f'''<c:calendar-query {NS}><d:prop><c:calendar-data/></d:prop><c:filter>
        <c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
        <c:time-range start="{stamp(start)}" end="{stamp(end)}"/>
        </c:comp-filter></c:comp-filter></c:filter></c:calendar-query>'''
        _, rows = self.multi(self.calendar, xml, 1, report=True)
        for href, props in rows.items():
            name = href.rsplit('/', 1)[1]
            require(href == self.resource(name), 'foreign_event')
            yield name, Event(props[C + 'calendar-data'].text, self.zone)

    def get(self, url, missing=False):
        status, h, data, _ = self.request('GET', url)
        if status == 404 and missing:
            return None, None
        require(status == 200, 'event_get_failed')
        tags = h.get_all('ETag', [])
        return Event(data.decode(), self.zone), tags[0] if len(tags) == 1 else None

    def mutate(self, url, method, body, headers, query=None):
        target = url if not query else url + '?' + urlencode(query)
        try:
            status, h, _, _ = self.request(method, target, body, headers)
        except IO_ERRORS:
            status, h = 0, {}
        if status == 412:
            raise Failure('etag_conflict' if method != 'POST' else 'unknown')
        require(status == 0 or status >= 500 or 200 <= status < 300, 'write_rejected')
        try:
            after, _ = self.get(url, missing=True)
        except (Failure, ValueError, KeyError, *IO_ERRORS):
            raise Failure('unknown') from None
        uncertain = not (200 <= status < 300)
        if method == 'POST' and uncertain:
            raise Failure('unknown')
        return after, h, uncertain

    def download(self, url, digest):
        status, _, data, _ = self.request('GET', url, download=True)
        require(status == 200 and hashlib.sha256(data).hexdigest() == digest, 'download_unverified')


def single(node, tag):
    found = node.findall(tag)
    require(len(found) == 1, 'ambiguous_property')
    return found[0]


def stamp(d):
    return d.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def moment(value, zone=timezone.utc):
    if re.fullmatch(r'\d{8}(?:T\d{6}Z?)?', value):
        fmt = '%Y%m%d' if len(value) == 8 else '%Y%m%dT%H%M%S'
        return datetime.strptime(value.rstrip('Z'), fmt).replace(tzinfo=timezone.utc if value.endswith('Z') else zone)
    d = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=zone)


def escape(text):
    return text.replace('\\', '\\\\').replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\n').replace(';', '\\;').replace(',', '\\,')


def fold(line):
    chunks = []
    data = line.encode()
    i = 0
    while i < len(data):
        end = min(len(data), i + (74 if i else 75))
        while end < len(data) and data[end] & 192 == 128:
            end -= 1
        chunks.append(data[i:end].decode())
        i = end
    return '\r\n '.join(chunks) + '\r\n'


def parse_line(raw):
    line = re.sub(r'\r?\n[ \t]', '', raw.rstrip('\r\n'))
    # Colons and semicolons inside quoted parameters belong to the parameter.
    quoted = False
    parts = []
    start = 0
    for i, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        if not quoted and char in ';:':
            parts.append(line[start:i])
            start = i + 1
            if char == ':':
                break
    else:
        raise Failure('invalid_ics')
    params = {}
    for part in parts[1:]:
        key, sep, val = part.partition('=')
        require(sep and key.upper() not in params, 'ambiguous_parameter')
        params[key.upper()] = val.strip('"')
    return parts[0].upper(), params, line[start:]


def _offset(value):
    if not re.fullmatch(r'[+-](?:[01][0-9]|2[0-3])[0-5][0-9]', value):
        return None
    delta = timedelta(hours=int(value[1:3]), minutes=int(value[3:]))
    return timezone(-delta if value[0] == '-' else delta)


class Event:
    """Keep raw physical lines for every untouched property and component."""
    def __init__(self, text, zone=timezone.utc):
        self.zone = zone
        require(isinstance(text, str) and '\x00' not in text, 'invalid_ics')
        self.raw = []
        for line in re.findall(r'[^\n]*\n|[^\n]+$', text):
            if line.startswith((' ', '\t')):
                require(self.raw, 'invalid_fold')
                self.raw[-1] += line
            else:
                self.raw.append(line)
        stack = []
        events = []
        self.managed = {}
        self.zones = {}
        vtimezone = ['VCALENDAR', 'VTIMEZONE']
        calendars = 0
        for i, raw in enumerate(self.raw):
            if not raw.strip():
                continue
            k, params, val = parse_line(raw)
            if k == 'BEGIN':
                if not stack:
                    require(val.upper() == 'VCALENDAR')
                    calendars += 1
                stack.append(val.upper())
                if stack == vtimezone:
                    tzids, offsets = [], set()
                elif len(stack) == 3 and stack[1] == 'VTIMEZONE':
                    obs_type, obs_from, obs_to = stack[-1], [], []
                elif len(stack) > 3 and stack[1] == 'VTIMEZONE':
                    offsets.add(None)
                if stack == ['VCALENDAR', 'VEVENT']:
                    props, alarms = {}, []
                if stack == ['VCALENDAR', 'VEVENT', 'VALARM']:
                    alarm_start = i
                continue
            if k == 'END':
                require(stack and val.upper() == stack[-1], 'invalid_component')
                if stack == vtimezone:
                    # Missing, ambiguous or changing offsets cannot define a fixed zone.
                    zone = offsets.pop() if len(offsets) == 1 and len(tzids) == 1 else None
                    for tzid in tzids:
                        self.zones[tzid] = zone if tzid and tzid not in self.zones else None
                elif len(stack) == 3 and stack[1] == 'VTIMEZONE':
                    fixed = (obs_type == 'STANDARD' and len(obs_from) == len(obs_to) == 1
                             and obs_from[0] is not None and obs_from[0] == obs_to[0])
                    offsets.add(obs_from[0] if fixed else None)
                if stack == ['VCALENDAR', 'VEVENT', 'VALARM']:
                    alarms.append((alarm_start, i + 1))
                if stack == ['VCALENDAR', 'VEVENT']:
                    events.append((props, alarms, i))
                stack.pop()
                continue
            require(stack)
            if stack == vtimezone and k == 'TZID':
                tzids.append(val)
            elif k in ('TZOFFSETFROM', 'TZOFFSETTO') and len(stack) == 3 and stack[1] == 'VTIMEZONE':
                values = obs_from if k == 'TZOFFSETFROM' else obs_to
                values.append(_offset(val) if val != '-0000' else None)
            if stack == ['VCALENDAR', 'VEVENT']:
                props.setdefault(k, []).append((i, params, val))
                if k == 'ATTACH' and 'MANAGED-ID' in params:
                    mid = params['MANAGED-ID']
                    require(mid and mid not in self.managed, 'unknown')
                    self.managed[mid] = val
        require(not stack and calendars == 1 and events, 'invalid_event')
        uids = {p['UID'][0][2] for p, _, _ in events if len(p.get('UID', [])) == 1}
        require(len(uids) == 1 and all(len(p.get('UID', [])) == 1 for p, _, _ in events), 'ambiguous_uid')
        self.uid = uids.pop()
        masters = [row for row in events if 'RECURRENCE-ID' not in row[0]]
        require(self.uid and (len(masters) == 1 or len(events) == 1), 'ambiguous_event')
        self.props, self.alarms, self.end_index = (masters or events)[0]
        self.recurring = len(events) > 1 or bool({'RRULE', 'RDATE', 'RECURRENCE-ID'} & self.props.keys())

    def value(self, key):
        items = self.props.get(key, [])
        require(len(items) <= 1, 'ambiguous_property')
        return items[0][2] if items else ''

    def time(self, key, *, strict=False):
        val = self.value(key)
        if not val:
            return None
        tz = self.props[key][0][1].get('TZID')
        if tz is None or len(val) == 8 or val.endswith('Z'):
            return moment(val, self.zone)
        name = re.sub(r'^/apple\.com/(?:[0-9]{8}_[0-9]+/)?', '', tz)
        try:
            zone = ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            if name == 'China Standard Time':
                zone = ZoneInfo('Asia/Shanghai')
            elif name in ('UTC', 'Etc/UTC', 'GMT'):
                zone = timezone.utc
            else:
                zone = _offset(name[3:]) if name.startswith(('GMT', 'UTC')) else None
                if zone is None:
                    zone = self.zones.get(tz)
        if zone is None:
            require(not strict, 'invalid_timezone')
            return None
        return moment(val, zone)

    def summary(self, name, *, strict=False):
        alarms = []
        for a, b in self.alarms:
            for line in self.raw[a+1:b-1]:
                key, params, v = parse_line(line)
                if key != 'TRIGGER':
                    continue
                m = re.fullmatch(r'([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', v)
                if m:
                    seconds = sum(int(n or 0) * weight for n, weight in zip(m.groups()[1:], (604800,86400,3600,60,1)))
                    seconds *= -1 if m[1] == '-' else 1
                    alarms.append({'relative_offset_seconds': seconds, 'minutes_before': -seconds / 60,
                                   'related': params.get('RELATED', 'START')})
                else:
                    alarms.append({'absolute_date': v})
        out = {'resource': name, 'uid': self.uid, 'alarms': alarms, 'managed_ids': sorted(self.managed), 'recurring': self.recurring}
        for k, prop in [('title', 'SUMMARY'), ('location', 'LOCATION'), ('notes', 'DESCRIPTION')]:
            out[k] = re.sub(r'\\(.)', lambda m: '\n' if m[1] in ('n','N') else m[1], self.value(prop))
        for key in ('start', 'end'):
            prop = 'DT' + key.upper()
            d = self.time(prop, strict=strict)
            out[key] = d.astimezone(self.zone).isoformat() if d else None
            if d is None and self.value(prop):
                _, params, raw = self.props[prop][0]
                out[key + '_raw'] = raw
                out[key + '_tzid'] = params['TZID']
                out[key + '_timezone_unparsed'] = True
        return out

    def patch(self, changes, alarms):
        lines = self.raw.copy()
        extra = []
        for key, val in changes.items():
            self.value(key)
            line = fold(key + ':' + val)
            if key in self.props:
                lines[self.props[key][0][0]] = line
            else:
                extra.append(line)
        if alarms is not None:
            for a, b in self.alarms:
                lines[a:b] = [''] * (b-a)
            for n in dict.fromkeys(alarms):
                extra.append(f'BEGIN:VALARM\r\nACTION:DISPLAY\r\nDESCRIPTION:Reminder\r\nTRIGGER:-PT{n}M\r\nEND:VALARM\r\n')
        lines[self.end_index:self.end_index] = extra
        return ''.join(lines).encode()


def file_data(path):
    f = Path(path)
    require(f.is_file() and f.stat().st_size <= LIMIT, 'file_too_large_or_invalid')
    with f.open('rb') as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT, 'file_too_large')
    return data, hashlib.sha256(data).hexdigest()


def attachment(client, args, url, before, headers, out):
    out['event_metadata_saved'] = True
    mid = args.managed_id
    if args.command != 'attach-add':
        require(mid in before.managed, 'managed_id_not_found')
        out.update(managed_id=mid, native_attachment_linked=True)
    if args.command == 'attach-verify':
        _, digest = file_data(args.file)
        client.download(before.managed[mid], digest)
        out.update(status='verified', attachment_uploaded=True, sha256=digest)
        return
    require(client.managed, 'managed_attachments_unsupported')
    if args.command == 'attach-remove':
        after, _, _ = client.mutate(url, 'POST', b'', headers, {'action':'attachment-remove', 'managed-id':mid})
        require(after and after.uid == before.uid and set(after.managed) == set(before.managed) - {mid}, 'cleanup_unverified')
        out.update(status='removed', native_attachment_linked=False)
        return
    data, digest = file_data(args.file)
    name = Path(args.file).name
    ext = Path(name).suffix
    require(not ext or re.fullmatch(r'\.[A-Za-z0-9]{1,16}', ext), 'unsafe_extension')
    mime = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    kind = 'image' if mime.startswith('image/') else 'document'
    upload = name if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}', name) else f'{kind}-{digest[:12]}{ext}'
    out.update(original_name=name, upload_name=upload, sha256=digest)
    headers.update({'Content-Type':mime, 'Content-Disposition':f'attachment; filename="{upload}"', 'Prefer':'return=representation'})
    after, response, _ = client.mutate(url, 'POST', data, headers, {'action':'attachment-add'})
    require(after and after.uid == before.uid and before.managed.keys() <= after.managed.keys(), 'unknown')
    added = after.managed.keys() - before.managed.keys()
    require(len(added) == 1, 'unknown')
    mid = added.pop()
    require(response.get_all('Cal-Managed-ID', [mid]) == [mid], 'unknown')
    out.update(managed_id=mid, native_attachment_linked=True, attachment_uploaded=True)
    client.download(after.managed[mid], digest)
    out.update(status='uploaded', download_verified=True)


def execute(args, client, out):
    cmd = args.command
    info = client.discover()
    if cmd == 'discover':
        out.update(info)
        return
    client.select(args.calendar, cmd)
    if cmd in ('list', 'event-create'):
        require(args.start < args.end, 'end_must_follow_start')
        records = [e.summary(n, strict=cmd == 'event-create') for n, e in client.query(args.start, args.end)]
        if cmd == 'list':
            out['events'] = records
            return
        start = args.start.astimezone(args.zone).isoformat()
        end = args.end.astimezone(args.zone).isoformat()
        for row in records:
            if (not row['recurring'] and row['start'] == start and row['end'] == end and
                    row['title'] == args.title and row['location'] == (args.location or '')):
                out.update(status='duplicate_skipped', event=row)
                return
        require(not records or args.allow_conflict, 'conflict_detected')
        uid = args.uid or str(uuid.uuid4())
        name = uid + '.ics'
        url = client.resource(name)
        headers = {'If-None-Match': '*'}
        before = Event('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//calendar-manager//EN\r\nBEGIN:VEVENT\r\n' + fold('UID:' + uid) + 'END:VEVENT\r\nEND:VCALENDAR\r\n', args.zone)
    else:
        name = args.resource
        url = client.resource(name)
        before, etag = client.get(url)
        uid = before.uid
        if cmd == 'event-get':
            out['event'] = before.summary(name)
            return
        if cmd != 'attach-verify':
            require(etag and re.fullmatch(r'"[^"\x00-\x20\x7f]*"', etag), 'strong_etag_required')
        if cmd == 'event-delete' and args.dry_run:
            out.update(status='dry_run', event=before.summary(name))
            return
        if cmd in ('event-update', 'event-delete', 'attach-add', 'attach-remove'):
            for key in ('DTSTART', 'DTEND'):
                before.time(key, strict=True)
        headers = {'If-Match': etag}
        if cmd.startswith('attach-'):
            attachment(client, args, url, before, headers, out)
            return
        if cmd == 'event-delete':
            after, _, uncertain = client.mutate(url, 'DELETE', None, headers)
            require(after is None, 'unknown')
            out.update(status='deleted', reconciled=uncertain)
            return
    changes = {}
    for key, val in [('SUMMARY', args.title), ('LOCATION', args.location), ('DESCRIPTION', args.notes)]:
        if val is not None:
            require(key != 'SUMMARY' or val.strip(), 'empty_title')
            changes[key] = escape(val)
    if args.start or args.end:
        start, end = args.start or before.time('DTSTART'), args.end or before.time('DTEND')
        require(start and end and start < end and 'DURATION' not in before.props, 'invalid_range')
        for key, d in [('DTSTART', args.start), ('DTEND', args.end)]:
            if d:
                require(len(before.value(key)) != 8, 'all_day_requires_explicit_conversion')
                changes[key] = stamp(d)
    require(changes or args.alarm_min, 'no_changes')
    changes['DTSTAMP'] = stamp(datetime.now(timezone.utc))
    payload = before.patch(changes, args.alarm_min)
    expected = Event(payload.decode(), args.zone).summary(name, strict=True)
    headers['Content-Type'] = 'text/calendar; charset=utf-8'
    after, _, uncertain = client.mutate(url, 'PUT', payload, headers)
    require(after and after.uid == uid, 'unknown')
    row = after.summary(name, strict=True)
    for item in (row, expected):
        item['alarms'].sort(key=lambda alarm: json.dumps(alarm, sort_keys=True))
    require(row == expected, 'unknown')
    out.update(status='created' if cmd == 'event-create' else 'updated', event=row, reconciled=uncertain)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Failure('invalid_arguments')


def minutes(s):
    require(re.fullmatch(r'[0-9]+', s), 'alarm_min_requires_nonnegative_minutes')
    return int(s)


def parse(argv):
    config = load()
    targets = ('list', 'event-get', 'event-create', 'event-update', 'event-delete',
               'attach-add', 'attach-verify', 'attach-remove')
    if argv and argv[0] in targets and not config.calendars and '--help' not in argv and '-h' not in argv:
        raise Failure(MISSING)
    parser = Parser(allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd in ('discover', *targets):
        p = sub.add_parser(cmd, allow_abbrev=False)
        p.add_argument('--server', default='https://caldav.icloud.com/')
        p.add_argument('--allow-insecure-localhost', action='store_true')
        p.add_argument('--timeout', type=float, default=15)
        group = p.add_mutually_exclusive_group()
        group.add_argument('--credentials-stdin', action='store_true')
        group.add_argument('--from-sops', action='store_true')
        p.add_argument('--sops-file')
        p.add_argument('--timezone', type=parse_zone, default=config.zone, dest='zone')
        if cmd != 'discover':
            p.add_argument('--calendar', required=True)
        if cmd not in ('discover','list','event-create'):
            p.add_argument('--resource', required=True)
        if cmd in ('list','event-create','event-update'):
            for key in ('--start','--end'):
                p.add_argument(key, required=cmd != 'event-update')
        if cmd in ('event-create','event-update'):
            p.add_argument('--title', required=cmd == 'event-create')
            p.add_argument('--location')
            p.add_argument('--notes')
            p.add_argument('--alarm-min', type=minutes, action='append')
        if cmd == 'event-delete':
            p.add_argument('--dry-run', action='store_true')
        if cmd == 'event-create':
            p.add_argument('--uid')
            p.add_argument('--allow-conflict', action='store_true')
        if cmd.startswith('attach-'):
            p.add_argument('--managed-id', required=cmd != 'attach-add')
            if cmd != 'attach-remove':
                p.add_argument('--file', required=True)
    args = parser.parse_args(argv)
    args.config = config
    if args.command != 'discover':
        config.require_calendar(args.calendar)
    require(args.from_sops or args.sops_file is None, 'invalid_arguments')
    for field in ('start', 'end'):
        if getattr(args, field, None) is not None:
            setattr(args, field, moment(getattr(args, field), args.zone))
    return args


def main(argv):
    out = {}
    if argv and argv[0].startswith('attach-'):
        out.update(event_metadata_saved=False, attachment_uploaded=False, native_attachment_linked=False,
                   phone_access_verified='unverified_requires_device_check')
    login = ()
    code = 0
    try:
        args = parse(argv)
        checked(args.server, args.allow_insecure_localhost)
        login = credentials(args)
        execute(args, Client(args, login), out)
    except Failure as exc:
        out['status'] = str(exc)
        if str(exc) == MISSING:
            out.update(exc.payload())
        code = 3 if str(exc) == 'conflict_detected' else 2
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, ET.ParseError, subprocess.SubprocessError, *IO_ERRORS):
        out['status'] = 'invalid_input_or_transport_error'
        code = 2
    def redact(v):
        if isinstance(v, dict):
            return {k:redact(x) for k,x in v.items()}
        if isinstance(v, list):
            return [redact(x) for x in v]
        if isinstance(v, str):
            for token in login:
                v = v.replace(token, '[redacted]')
            return re.sub(r'(?i)https?://\S+|\S+@\S+', '[redacted]', v)
        return v
    print(json.dumps(redact(out), ensure_ascii=False))
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
