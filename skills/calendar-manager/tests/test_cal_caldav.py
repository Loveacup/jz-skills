import contextlib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import os
import random
from functools import partial
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import cal_caldav as dav

fixture_event = partial(dav.Event, zone=dav.ZoneInfo('Asia/Shanghai'))

HOME = '/home/'
CAL = HOME + 'main/'
RESOURCE = CAL + 'item.ics'
BASE = ('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:item\r\nSUMMARY:Original\r\n'
        'DTSTART:20270615T020000Z\r\nDTEND:20270615T030000Z\r\n'
        'BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT60M\r\nEND:VALARM\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
WINDOW = ['--start','2027-06-15T10:00','--end','2027-06-15T11:00']
DATA = bytes(range(256)) * 4


JAN = ['--start', '2027-01-01T20:00', '--end', '2027-01-01T21:00']


def zone(tzid, standard, daylight=None):
    text = (f'BEGIN:VTIMEZONE\r\nTZID:{tzid}\r\nBEGIN:STANDARD\r\nDTSTART:19700101T000000\r\n'
            f'TZOFFSETFROM:{standard}\r\nTZOFFSETTO:{standard}\r\nEND:STANDARD\r\n')
    if daylight is not None:
        text += (f'BEGIN:DAYLIGHT\r\nDTSTART:20270314T020000\r\nTZOFFSETFROM:{daylight}\r\nTZOFFSETTO:{daylight}\r\n'
                 'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU\r\nEND:DAYLIGHT\r\n')
    return text + 'END:VTIMEZONE\r\n'


def zoned(start, end, zones=''):
    return (BASE.replace('DTSTART:20270615T020000Z', f'DTSTART;TZID="{start}":20270101T120000')
            .replace('DTEND:20270615T030000Z', f'DTEND;TZID="{end}":20270101T130000')
            .replace('END:VCALENDAR', zones + 'END:VCALENDAR'))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, code=200, data=b'', **headers):
        self.send_response(code)
        self.send_header('Content-Length', str(len(data)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def multi(self, rows):
        xml = f'<d:multistatus {dav.NS}>'
        for url, props in rows:
            xml += (f'<d:response><d:href>{url}</d:href><d:propstat><d:prop>{props}</d:prop>'
                    '<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>')
        self.respond(207, (xml + '</d:multistatus>').encode())

    def handle_request(self):
        s = self.server
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        s.log.append((self.command, self.path, self.headers, body))
        mode = s.mode
        if self.command == 'PROPFIND':
            if self.path == '/':
                return self.multi([('/', '<d:current-user-principal><d:href>/principal/</d:href></d:current-user-principal>')])
            if self.path == '/principal/':
                return self.multi([(self.path, '<c:calendar-home-set><d:href>/home/</d:href></c:calendar-home-set>')])
            kind = '<c:calendar/>' if mode != 'local' else '<d:collection/>'
            props = f'<d:displayname>Work</d:displayname><d:resourcetype>{kind}</d:resourcetype>'
            if mode == 'readonly':
                props += '<d:current-user-privilege-set><d:privilege><d:read/></d:privilege></d:current-user-privilege-set>'
            rows = [('/other/main/' if mode == 'outside' else CAL, props)]
            if mode == 'mixed':
                kind = '<d:resourcetype><c:calendar/></d:resourcetype>'
                rows.extend([('/inbox/', ''), ('/outbox/', '<d:displayname>Personal</d:displayname>'),
                             ('/notification/', '<d:resourcetype/><d:displayname>Personal</d:displayname>'),
                             ('/tasks/', kind), (HOME+'empty/', kind+'<d:displayname/>'),
                             ('https://invalid.test/other/', kind+'<d:displayname>Other</d:displayname>'),
                             ('/other/', kind+'<d:displayname>Tasks</d:displayname>')])
            if mode.startswith('foreign:'):
                rows.append((mode[8:], props))
            if mode == 'duplicate':
                rows.append((HOME+'second/', props))
            return self.multi(rows)
        if self.command == 'OPTIONS':
            return self.respond(DAV='1, calendar-access' + ('' if mode == 'unsupported' else ', calendar-managed-attachments'))
        if self.command == 'REPORT':
            href = '/outside/item.ics' if mode == 'foreign' else RESOURCE
            return self.multi([] if not s.ics else [(href, '<c:calendar-data>'+escape(s.ics)+'</c:calendar-data>')])
        if self.command == 'GET':
            if self.path == RESOURCE:
                if mode == 'redirect-read':
                    return self.respond(302, Location='/other/item.ics')
                if not s.ics:
                    return self.respond(404)
                if mode == 'missing':
                    return self.respond(200, s.ics.encode())
                return self.respond(200, s.ics.encode(), ETag='W/"old"' if mode == 'weak' else '"strong"')
            if self.path == '/private-download':
                if mode == 'loop':
                    return self.respond(302, Location='/private-download')
                if mode == 'cross':
                    return self.respond(307, Location=s.origin.replace('127.0.0.1','localhost')+'bytes')
            return self.respond(200, b'corrupt' if mode == 'corrupt' else DATA)
        if mode == 'etag' or (self.headers.get('If-None-Match') == '*' and s.ics):
            return self.respond(412)
        if mode == 'redirect-write':
            return self.respond(307, Location=s.origin.replace('127.0.0.1','localhost')+'other')
        if self.command == 'PUT':
            if mode != 'lost':
                s.ics = body.decode()
        elif self.command == 'DELETE':
            s.ics = None
        elif self.path.endswith('action=attachment-add'):
            if mode != 'zero':
                s.ics = s.ics.replace('END:VEVENT', s.attach + 'END:VEVENT')
                if mode == 'many':
                    s.ics = s.ics.replace('END:VEVENT', s.attach.replace('A+B','other') + 'END:VEVENT')
            if mode == 'location':
                return self.respond(200, Location=s.origin+'opaque')
            if mode in ('id','mismatch'):
                return self.respond(200, **{'Cal-Managed-ID':'wrong' if mode == 'mismatch' else 'A+B'})
        elif 'action=attachment-remove' in self.path and mode != 'residual':
            s.ics = s.ics.replace(s.attach,'')
        if mode == 'timeout':
            time.sleep(.4)
            return
        return self.respond(503 if mode in ('lost','server') else 200)

    do_GET = do_PROPFIND = do_OPTIONS = do_REPORT = do_POST = do_DELETE = do_PUT = handle_request


class CalDAV(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.s.origin = f'http://127.0.0.1:{cls.s.server_port}/'
        cls.s.attach = 'ATTACH;FILENAME="a:b;c";MANAGED-\r\n ID="A+B":' + cls.s.origin + 'private-download\r\n'
        cls.addClassCleanup(cls.s.server_close)
        threading.Thread(target=cls.s.serve_forever, args=(.01,), daemon=True).start()
        cls.addClassCleanup(cls.s.shutdown)
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.enterClassContext(patch.dict(os.environ, {
            'CALENDAR_MANAGER_CONFIG': str(Path(tmp.name) / 'absent.json'),
            'CALENDAR_MANAGER_ALLOWED_CALENDARS': 'Work,Personal,Family,Travel',
            'CALENDAR_MANAGER_TIMEZONE': 'Asia/Shanghai', 'CALENDAR_MANAGER_SOPS_FILE': ''}))
        cls.file = Path(tmp.name) / '文档.pdf'
        cls.file.write_bytes(DATA)

    def setUp(self):
        self.s.mode = 'normal'
        self.s.ics = BASE
        self.s.log = []

    def invoke(self, cmd, *extra, code=0, calendar='Work', resource='item.ics'):
        args = [cmd, '--allow-insecure-localhost','--server',self.s.origin,'--credentials-stdin']
        if cmd != 'discover':
            args += ['--calendar', calendar]
        if cmd not in ('list','discover','event-create'):
            args += ['--resource',resource]
        if cmd in ('attach-add','attach-verify'):
            args += ['--file',str(self.file)]
        if cmd in ('attach-remove','attach-verify'):
            args += ['--managed-id','A+B']
        login = {'username': 'synthetic' + chr(64) + 'invalid.test', 'app_password': 'unit-' + 'only'}
        buf = io.StringIO()
        with patch.object(sys,'stdin',io.StringIO(json.dumps(login))), contextlib.redirect_stdout(buf):
            rc = dav.main(args + list(extra))
        text = buf.getvalue()
        self.assertEqual(rc, code, text)
        for token in (*login.values(), self.s.origin, '/private-download'):
            self.assertNotIn(token, text)
        out = json.loads(text)
        if cmd.startswith('attach-'):
            self.assertEqual(out['phone_access_verified'], 'unverified_requires_device_check')
            self.assertTrue({'event_metadata_saved','attachment_uploaded','native_attachment_linked'} <= out.keys())
        return out

    def writes(self):
        return [r for r in self.s.log if r[0] in ('PUT','POST','DELETE')]

    def test_options_home(self):
        self.assertTrue(self.invoke('discover')['managed_attachments'])
        self.assertEqual([r[1] for r in self.s.log if r[0]=='OPTIONS'], [HOME])

    def test_calendar_guard(self):
        for name in ('绘画','合唱','Outside','Denied','Work '):
            self.invoke('event-delete',calendar=name,code=2)
        self.assertFalse(self.s.log)
        for mode in ('local','duplicate','outside','readonly','redirect-read','weak'):
            self.s.mode = mode
            self.invoke('event-delete',code=2)
        self.assertFalse(self.writes())

    def test_delete_preview(self):
        result = self.invoke('event-delete', '--dry-run')
        self.assertEqual(result, {'status': 'dry_run', 'event': fixture_event(BASE).summary('item.ics')})
        self.assertEqual(self.s.log[-1][:2], ('GET', RESOURCE))
        self.assertEqual(self.s.ics, BASE)
        for mode in ('weak', 'missing'):
            self.s.mode = mode
            for flags in ([], ['--dry-run']):
                self.assertEqual(self.invoke('event-delete', *flags, code=2)['status'], 'strong_etag_required')
        for mode in ('readonly', 'outside', 'duplicate', 'redirect-read'):
            self.s.mode = mode
            self.invoke('event-delete', '--dry-run', code=2)
        self.invoke('event-update', '--dry-run', '--title', 'x', code=2)
        self.assertFalse(self.writes())

    def test_collection_filter(self):
        self.s.mode = 'mixed'
        self.assertEqual(self.invoke('discover')['calendars'], ['Work'])
        for href in (HOME, HOME+'nested/main/', HOME+'missing', '/home-other/main/', 'https://invalid.test/home/main/'):
            self.s.mode = 'foreign:' + href
            self.assertEqual(self.invoke('discover', code=2)['status'], 'foreign_calendar')
        self.assertFalse(self.writes())

    def test_default_ports(self):
        host = 'https://caldav.icloud.com'
        for origin, port in ((host, '443'), ('http://localhost', '80')):
            for explicit in ('', ':' + port):
                self.assertEqual(dav.resolve(origin+explicit+HOME, CAL), origin+CAL)
                self.assertEqual(dav.resolve(origin+HOME, origin+explicit+CAL), origin+CAL)
            self.assertEqual(dav.resolve(origin+':8443'+HOME, CAL), origin+':8443'+CAL)
        client = dav.Client(dav.parse(['discover', '--server', host+':443/']), ('test', 'only'))
        from email.message import Message
        def request(method, url, *args, **kwargs):
            if method == 'OPTIONS':
                return 200, Message(), b'', url
            href, props = {
                host+'/': ('/', '<d:current-user-principal><d:href>/p/</d:href></d:current-user-principal>'),
                host+'/p/': ('/p/', f'<c:calendar-home-set><d:href>{host}:443/home/</d:href></c:calendar-home-set>'),
                host+HOME: (host+CAL, '<d:resourcetype><c:calendar/></d:resourcetype><d:displayname>Work</d:displayname>')
            }[url]
            xml = (f'<d:multistatus {dav.NS}><d:response><d:href>{href}</d:href><d:propstat><d:prop>{props}</d:prop>'
                   '<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response></d:multistatus>')
            return 207, Message(), xml.encode(), url
        with patch.object(client, 'request', request):
            self.assertEqual(client.discover()['calendars'], ['Work'])
            client.select('Work', 'list')
            self.assertEqual(client.calendar, host+CAL)

    def test_invitation_paths(self):
        client = dav.Client(dav.parse(['discover']), ('test', 'only'))
        client.calendar = client.root + 'main/'
        for token in ('@', '%40', '%20', '%2B', '%E6%B5%8B', '%7e'):
            name = 'invite' + token + 'host.ics'
            self.assertEqual(client.resource(name), client.calendar+name)
            self.assertEqual(dav.dav_path(client.resource(name)), '/main/'+name)
        bad = ['.', '..', '//', '/./', '/../', '?', '#', chr(92), '%', '%2', '%gg', '%c0%af', '%ff']
        for n in (*range(32), 35, 37, 46, 47, 63, 92, 127):
            if chr(n) not in './':
                bad.append(chr(n))
            for fmt in ('02x', '02X'):
                for depth in range(3):
                    bad.append('%' + '25'*depth + format(n, fmt))
        self.assertEqual(dav.dav_path(client.calendar+'a/x.ics'), '/main/a/x.ics')
        with self.assertRaises(dav.Failure):
            client.resource('a/x.ics')
        for token in bad:
            name = token + '/x.ics' if token in ('.', '..') else 'a' + token + 'x.ics'
            with self.subTest(token=token):
                for check in (lambda: client.resource(name), lambda: dav.dav_path(client.calendar+name),
                              lambda: dav.resolve(client.calendar, name)):
                    with self.assertRaises(dav.Failure):
                        check()

    def test_fixed_timezone_and_duplicate(self):
        self.s.ics = zoned('CustomUTC', 'CustomUTC', zone('CustomUTC', '+0000'))
        for row in (self.invoke('list', *JAN)['events'][0], self.invoke('event-get')['event']):
            self.assertEqual(row['start'], '2027-01-01T20:00:00+08:00')
            self.assertEqual(row['end'], '2027-01-01T21:00:00+08:00')
        self.assertEqual(self.invoke('event-create', *JAN, '--title', 'Original')['status'], 'duplicate_skipped')
        self.s.ics = self.s.ics.replace('DTEND;TZID="CustomUTC":20270101T130000\r\n', '')
        self.assertEqual(self.invoke('event-create', *JAN, '--title', 'Original', code=3)['status'], 'conflict_detected')
        self.assertFalse(self.writes())

    def test_unparsed_timezone_reads_and_writes(self):
        transition = zone('Custom', '-0500').replace('TZOFFSETTO:-0500', 'TZOFFSETTO:-0400').replace(
            '19700101T000000', '20270314T020000')
        cases = [('Seasonal', zone('Seasonal', '+0000', '+0100')), ('Unknown/Test', ''),
                 ('Custom', transition.replace('STANDARD', 'DAYLIGHT')), ('Custom', transition),
                 ('Custom', transition.replace('TZOFFSETFROM:-0500\r\n', ''))]
        for tz, zones in cases:
            with self.subTest(tz=tz, zones=zones):
                self.s.ics = zoned(tz, tz, zones)
                for row in (self.invoke('list', *JAN)['events'][0], self.invoke('event-get')['event']):
                    for key, raw in [('start', '20270101T120000'), ('end', '20270101T130000')]:
                        self.assertIsNone(row[key])
                        self.assertEqual(row[key + '_raw'], raw)
                        self.assertEqual(row[key + '_tzid'], tz)
                        self.assertIs(row[key + '_timezone_unparsed'], True)
                result = self.invoke('event-create', *JAN, '--title', 'Original', '--allow-conflict', code=2)
                self.assertEqual(result['status'], 'invalid_timezone')
                for start, end in [(tz, tz), (tz, 'UTC'), ('UTC', tz)]:
                    self.s.ics = zoned(start, end, zones)
                    for args in [JAN, JAN[:2], JAN[2:]]:
                        self.assertEqual(self.invoke('event-update', *args, code=2)['status'], 'invalid_timezone')
        self.assertFalse(self.writes())

    def test_timezone_aliases(self):
        for tz, hour in [('China Standard Time', '10:00'), ('GMT+0800', '10:00'), ('GMT+0530', '12:30'),
                         ('UTC-0345', '21:45'), ('UTC', '18:00'), ('Etc/UTC', '18:00'), ('GMT', '18:00'),
                         ('/apple.com/20070129_1/America/New_York', '22:00'), ('/apple.com/Asia/Tokyo', '09:00')]:
            with self.subTest(tz=tz):
                ics = BASE.replace('DTSTART:20270615T020000Z', f'DTSTART;TZID="{tz}":20270615T100000')
                event = fixture_event(ics.replace('END:VCALENDAR', zone(tz, '+0100') + 'END:VCALENDAR'))
                for strict in (False, True):
                    self.assertEqual(event.summary('item', strict=strict)['start'], f'2027-06-15T{hour}:00+08:00')

    def test_independent_fixed_offsets(self):
        zones = zone('East', '+0545', '+0545').replace('DAYLIGHT', 'STANDARD') + zone('West', '-0330')
        row = fixture_event(zoned('East', 'West', zones)).summary('item', strict=True)
        self.assertEqual(row['start'], '2027-01-01T14:15:00+08:00')
        self.assertEqual(row['end'], '2027-01-02T00:30:00+08:00')
        row = fixture_event(zoned('UTC+2359', 'GMT-2359')).summary('item', strict=True)
        self.assertEqual(row['start'], '2026-12-31T20:01:00+08:00')
        self.assertEqual(row['end'], '2027-01-02T20:59:00+08:00')

    def test_invalid_timezone_boundaries(self):
        cases = [('../invalid', ''), ('china standard time', ''), ('Custom', zone('Custom', '+0000') * 2),
                 ('Custom', zone('Custom', '+0000', '+0100').replace('TZOFFSETTO:+0100\r\n', '')),
                 ('Custom', 'BEGIN:VTIMEZONE\r\nTZID:Custom\r\nTZOFFSETTO:+0000\r\nEND:VTIMEZONE\r\n')]
        fixed = zone('Custom', '+0000')
        for kind in ('DAYLIGHT', 'X-UNKNOWN'):
            cases.append(('Custom', fixed.replace('STANDARD', kind)))
            cases.append(('Custom', zone('Custom', '+0000', '+0000').replace('DAYLIGHT', kind)))
        cases.append(('Custom', 'BEGIN:VTIMEZONE\r\nTZID:Custom\r\nEND:VTIMEZONE\r\n'))
        cases.append(('Custom', fixed.replace('END:STANDARD', 'BEGIN:X-UNKNOWN\r\nEND:X-UNKNOWN\r\nEND:STANDARD')))
        cases.append(('Custom', zone('Custom', '+0000', '+0100').replace('DAYLIGHT', 'STANDARD')))
        for field in ('TZOFFSETFROM', 'TZOFFSETTO'):
            line = f'{field}:+0000\r\n'
            for replacement in ('', line * 2, f'{field}:+2400\r\n'):
                cases.append(('Custom', fixed.replace(line, replacement)))
        for bad in ('+2400', '-0060', '+1', '0800', '+08:00', '+080000', '+０８００', '+0000 ', ''):
            cases.extend([('GMT' + bad, ''), ('UTC' + bad, '')] if bad else [])
            cases.append(('Custom', zone('Custom', bad)))
        cases.append(('Custom', zone('Custom', '-0000')))
        for tz, zones in cases:
            with self.subTest(tz=tz, zones=zones):
                event = fixture_event(zoned(tz, 'UTC', zones))
                self.assertIsNone(event.time('DTSTART'))
                self.assertNotIn('end_timezone_unparsed', event.summary('item'))
                with self.assertRaisesRegex(dav.Failure, '^invalid_timezone$'):
                    event.time('DTSTART', strict=True)

    def test_floating_date_and_utc(self):
        for value, hour in [('20270615T020000', '02'), ('20270615', '00'), ('20270615T020000Z', '10')]:
            row = fixture_event(BASE.replace('20270615T020000Z', value)).summary('item', strict=True)
            self.assertEqual(row['start'], f'2027-06-15T{hour}:00:00+08:00')

    def test_resource_scope(self):
        for value in ('../item.ics','a/other.ics','%2e%2e.ics','//host/item.ics','a?b.ics','a\\b.ics'):
            self.invoke('event-delete',resource=value,code=2)
        self.s.mode = 'foreign'
        self.invoke('event-create',*WINDOW,'--title','x','--allow-conflict',code=2)
        self.assertFalse(self.writes())

    def test_url_boundaries(self):
        for prefix in ('','p1-','p123-'):
            for port in ('',':443',':8443'):
                self.assertTrue(dav.checked('https://'+prefix+'caldav.icloud.com'+port+'/')[1])
        host = 'caldav.icloud.com'
        for bad in ('http://'+host,'https://'+host+'.invalid','https://'+host+':80','https://'+host+':0',
                    'https://'+host+':','https://'+host+chr(64)+'invalid','https://user'+chr(64)+host,'https://'+host+'\\evil',
                    'https://'+host+'\n','https://'+host+'.','https://127.0.0.1','https://p-calDav.icloud.com'):
            with self.assertRaises((ValueError,dav.Failure)):
                dav.checked(bad)
        self.assertFalse(dav.checked('https://files.icloud-content.com/data', download=True)[1])
        with self.assertRaises(dav.Failure):
            dav.checked('http://127.0.0.2/', True)

    def test_no_password_option(self):
        self.invoke('discover','--password','forbidden',code=2)
        self.assertFalse(self.s.log)

    def test_duplicate_and_conflict(self):
        self.assertEqual(self.invoke('event-create',*WINDOW,'--title','Original')['status'],'duplicate_skipped')
        self.assertEqual(self.invoke('event-create',*WINDOW,'--title','Other',code=3)['status'],'conflict_detected')
        self.assertFalse(self.writes())
        self.assertEqual(self.invoke('event-create',*WINDOW,'--title','Other','--allow-conflict','--uid','item',code=2)['status'], 'etag_conflict')
        self.assertEqual(self.writes()[0][2]['If-None-Match'],'*')

    def test_create_list_delete(self):
        self.s.ics = None
        self.invoke('event-create',*WINDOW,'--title','x,;\\\né文𐍈','--uid','item','--alarm-min','0')
        self.assertEqual(self.writes()[0][1], RESOURCE)
        self.assertEqual(self.invoke('list',*WINDOW)['events'][0]['title'],'x,;\\\né文𐍈')
        self.assertEqual(self.invoke('event-delete')['status'],'deleted')
        self.assertEqual(self.writes()[-1][2]['If-Match'],'"strong"')
        self.assertEqual(self.s.log[-1][:2], ('GET',RESOURCE))

    def test_alarm_update(self):
        for _ in range(2):
            row = self.invoke('event-update','--alarm-min','30','--alarm-min','15','--alarm-min','15')['event']
            self.assertCountEqual([(a['minutes_before'],a['relative_offset_seconds']) for a in row['alarms']], [(30,-1800),(15,-900)])
        self.assertIn('TRIGGER:-PT15M',self.s.ics)
        self.assertEqual(self.invoke('event-update','--title','Changed')['event']['alarms'],row['alarms'])

    def test_invalid_alarm_and_range(self):
        self.invoke('event-update','--alarm-min','-1',code=2)
        self.invoke('event-update','--start','2027-06-15T11:00',code=2)
        self.assertFalse(self.writes())

    def test_preserve_raw_components(self):
        tz = 'BEGIN:VTIMEZONE\r\nTZID:Asia/Shanghai\r\nX-RAW:a\r\n b\r\nEND:VTIMEZONE\r\n'
        props = 'RRULE:FREQ=WEEKLY\r\nEXDATE:20270622T020000Z\r\nX-UNKNOWN;P=Q:abc\r\n' + self.s.attach
        exception = 'BEGIN:VEVENT\r\nUID:item\r\nRECURRENCE-ID:20270629T020000Z\r\nSUMMARY:Except\r\nEND:VEVENT\r\n'
        self.s.ics = BASE.replace('BEGIN:VEVENT',tz+'BEGIN:VEVENT').replace('SUMMARY:',props+'SUMMARY:').replace('END:VCALENDAR',exception+'END:VCALENDAR')
        self.invoke('event-update','--title','New')
        for raw in (tz,props,exception):
            self.assertIn(raw,self.s.ics)
        self.assertEqual(self.writes()[0][2]['If-Match'],'"strong"')

    def test_seeded_fold_roundtrip(self):
        rng = random.Random(8607)
        for n in (*range(70,81), 150, 512, 4096):
            text = ''.join(rng.choice('xé文𐍈;,\\\n') for _ in range(n))
            raw = dav.fold('SUMMARY:' + dav.escape(text))
            self.assertTrue(all(len(line.encode()) <= 75 for line in raw.splitlines()))
            self.assertEqual(fixture_event(BASE.replace('SUMMARY:Original\r\n',raw)).summary('item')['title'], text)

    def test_etag(self):
        self.s.mode = 'etag'
        self.assertEqual(self.invoke('event-update','--title','x',code=2)['status'],'etag_conflict')
        self.assertEqual(self.s.ics,BASE)
        self.assertEqual(len(self.writes()),1)

    def test_timeout_and_server_reconcile(self):
        for mode in ('timeout','server','lost'):
            self.s.mode = mode
            self.s.log = []
            out = self.invoke('event-update','--title',mode,'--timeout','0.15',code=2 if mode=='lost' else 0)
            self.assertEqual(out['status'],'unknown' if mode=='lost' else 'updated')
            self.assertEqual(len(self.writes()),1)
            self.assertEqual(self.s.log[-1][:2],('GET',RESOURCE))

    def test_attachment_success_shapes(self):
        for mode in ('location','id','normal'):
            self.s.mode = mode
            self.s.ics = BASE
            out = self.invoke('attach-add')
            self.assertEqual(out['managed_id'],'A+B')
            self.assertTrue(out['download_verified'])
            self.assertEqual(out['sha256'],hashlib.sha256(DATA).hexdigest())
            self.assertEqual(out['original_name'],self.file.name)
            self.assertTrue(out['upload_name'].isascii() and out['upload_name'].endswith('.pdf'))
            method, path, h, body = self.writes()[-1]
            self.assertEqual((method,path,body),('POST',RESOURCE+'?action=attachment-add',DATA))
            self.assertEqual(h['Prefer'],'return=representation')
            self.assertEqual(h['Content-Type'],'application/pdf')
            self.assertEqual(h['Content-Disposition'], 'attachment; filename="'+out['upload_name']+'"')
            self.assertIsNotNone(self.s.log[-1][2].get('Authorization'))
            self.assertEqual(self.invoke('attach-verify')['status'],'verified')

    def test_attachment_ambiguity(self):
        for mode in ('zero','many','mismatch','timeout','server','etag'):
            self.s.mode = mode
            self.s.log = []
            self.s.ics = BASE
            self.assertEqual(self.invoke('attach-add','--timeout','0.15',code=2)['status'],'unknown')
            self.assertEqual([r[0] for r in self.writes()],['POST'])
            if mode != 'etag':
                self.assertEqual(self.s.log[-1][:2],('GET',RESOURCE))

    def test_unsupported(self):
        self.s.mode = 'unsupported'
        self.invoke('attach-add',code=2)
        self.assertFalse(self.writes())

    def test_download_hash(self):
        self.s.mode = 'corrupt'
        self.assertEqual(self.invoke('attach-add',code=2)['status'],'download_unverified')
        self.assertEqual(len(self.writes()),1)

    def test_redirect_cross_origin(self):
        self.s.mode = 'cross'
        self.invoke('attach-add')
        self.assertIsNotNone(self.s.log[-2][2].get('Authorization'))
        self.assertIsNone(self.s.log[-1][2].get('Authorization'))
        self.assertEqual(self.s.log[-1][1],'/bytes')

    def test_redirect_limit(self):
        self.s.mode = 'loop'
        self.invoke('attach-add',code=2)
        self.assertEqual(sum(path=='/private-download' for _,path,_,_ in self.s.log),6)

    def test_no_write_redirect(self):
        self.s.mode = 'redirect-write'
        self.invoke('event-update','--title','x',code=2)
        self.assertEqual([r[1] for r in self.writes()],[RESOURCE])

    def test_remove_and_residual(self):
        self.s.ics = BASE.replace('END:VEVENT',self.s.attach+'END:VEVENT')
        self.s.mode = 'residual'
        self.assertEqual(self.invoke('attach-remove',code=2)['status'],'cleanup_unverified')
        self.s.mode = 'normal'
        self.assertEqual(self.invoke('attach-remove')['status'],'removed')
        self.assertEqual([row[:2] for row in self.writes()],[('POST',RESOURCE+'?action=attachment-remove&managed-id=A%2BB')]*2)
        self.assertEqual(self.s.ics,BASE)

    def test_file_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'edge.pdf'
            for n in (dav.LIMIT-1,dav.LIMIT,dav.LIMIT+1):
                with path.open('wb') as fp:
                    fp.truncate(n)
                if n > dav.LIMIT:
                    with self.assertRaises(dav.Failure):
                        dav.file_data(path)
                else:
                    self.assertEqual(len(dav.file_data(path)[0]),n)

    def test_discovery_before_configuration(self):
        self.s.mode = 'mixed'
        with patch.dict(os.environ, CALENDAR_MANAGER_ALLOWED_CALENDARS=''):
            self.assertEqual(self.invoke('discover')['calendars'], ['Work'])
            self.s.log.clear()
            self.assertEqual(self.invoke('event-get', code=2)['status'], 'allowed_calendars_not_configured')
            self.assertFalse(self.s.log)

    def test_timezone_precedence(self):
        with patch.dict(os.environ, CALENDAR_MANAGER_TIMEZONE='UTC'):
            self.assertEqual(self.invoke('event-get')['event']['start'], '2027-06-15T02:00:00+00:00')
            self.assertEqual(self.invoke('event-get', '--timezone', 'Asia/Tokyo')['event']['start'],
                             '2027-06-15T11:00:00+09:00')
            self.assertEqual(self.invoke('list', *WINDOW, '--timezone', 'Asia/Shanghai')['events'][0]['start'],
                             '2027-06-15T10:00:00+08:00')
