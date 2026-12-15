import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
# Compile the production policy functions without the live-store entry point.
HARNESS = '''
let args = Array(CommandLine.arguments.dropFirst())
switch args[0] {
case "scope", "reminder":
    let choices = args.dropFirst(2).enumerated().map { i, source in
        Scope(title: args[1], id: String(i), writable: source != "readonly",
              source: source == "local" ? .local : source == "sub" ? .subscribed : source == "birthdays" ? .birthdays : .calDAV)
    }
    finish(["id": select(args[1], choices, reminder: args[0] == "reminder")])
case "auth":
    authorize(EKAuthorizationStatus(rawValue: Int(args[1])!)!, reminder: args.last != "event")
    finish(["allowed": true])
case "alarms":
    let item = EKEvent(eventStore: EKEventStore())
    item.alarms = [EKAlarm(relativeOffset: -3600)]
    let o = Options(Array(args.dropFirst()), "alarm-min")
    replaceAlarms(item, o)
    replaceAlarms(item, o)
    finish(["seconds": (item.alarms ?? []).map { $0.relativeOffset }])
case "redact":
    finish([args[2]: [["source": sourceTitle(args[1])]]])
case "notes":
    let store = EKEventStore()
    let item = EKEvent(eventStore: store)
    item.calendar = EKCalendar(for: .event, eventStore: store)
    item.calendar.title = "Work"
    item.startDate = date("2027-06-15T10:00")
    item.endDate = date("2027-06-15T11:00")
    item.notes = args[1]
    finish(["events": [eventJSON(item)], "event": eventJSON(item)])
case "delete":
    let kind = args[1]
    let o = Options(Array(args.dropFirst(2)), "dry-run")
    try deleteItem(o, kind: kind, id: "synthetic", item: [kind + "_id": "synthetic"]) {
        FileHandle.standardError.write(Data("removed".utf8))
    }
default:
    let start = date("2027-06-15T10:00"), end = date(args[1])
    checkRange(start, end)
    let x = Slot(title:"x", start:start, end:end, location:"room")
    let y = Slot(title:"y", start:start, end:end, location:"room")
    let z = Slot(title:"z", start:end, end:end.addingTimeInterval(60), location:"room")
    let others = args[2] == "duplicate" ? [y, x] : args[2] == "adjacent" ? [z] : [y]
    let idx = checkAdd(x, others, allow: args[2] == "allow")
    finish(["index": idx ?? -1, "start": iso.string(from:start)])
}
'''


class EventKitPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        src = Path(temp.name) / 'main.swift'
        (src.parent / 'calendar_config.py').write_bytes((SCRIPTS / 'calendar_config.py').read_bytes())
        cls.env = {'PATH': os.environ['PATH'], 'HOME': temp.name,
                   'CALENDAR_MANAGER_CONFIG': str(src.parent / 'config.json'),
                   'CALENDAR_MANAGER_ALLOWED_CALENDARS': 'Work,Personal,Family,Travel',
                   'CALENDAR_MANAGER_TIMEZONE': 'Asia/Shanghai'}
        src.write_text((SCRIPTS / 'cal_eventkit.swift').read_text() + '\n' + HARNESS)
        cls.binary = Path(temp.name) / 'policy'
        subprocess.run(['swiftc', '-D', 'POLICY_TEST', src, '-o', cls.binary], check=True)

    def invoke(self, *args, code=0):
        p = subprocess.run([self.binary, *args], env=self.env, capture_output=True, timeout=10)
        self.assertEqual(p.returncode, code, p.stderr)
        return json.loads(p.stdout)

    def test_calendar_allowlist(self):
        for name in ('Work','Personal','Family','Travel'):
            self.assertEqual(self.invoke('scope', name, 'local','dav')['id'], '1')
            for invalid in (name[:-1], name + ' ', name + '1'):
                self.assertEqual(self.invoke('scope', invalid, 'dav', code=2)['error'], 'calendar_forbidden')

    def test_sources_and_ambiguity(self):
        for sources in [('local',), ('sub',), ('birthdays',), ('readonly',), ('dav','dav'), ()]:
            self.assertEqual(self.invoke('scope', 'Work', *sources, code=2)['error'], 'calendar_missing_or_ambiguous')

    def test_reminder_access(self):
        for n in (0,1,2,4):
            self.assertEqual(self.invoke('auth', str(n), code=2)['error'], 'reminder_full_access_required')
        self.assertTrue(self.invoke('auth', '3')['allowed'])

    def test_alarm_replacement_seeded(self):
        rng = random.Random(363)
        for values in ([30,15,30], [0], [60], *[[rng.randrange(1441) for _ in range(8)] for _ in range(6)]):
            args = [x for n in values*2 for x in ('--alarm-min', str(n))]
            self.assertCountEqual(self.invoke('alarms', *args)['seconds'], [-60*n for n in set(values)])

    def test_alarm_preservation_and_invalid_input(self):
        self.assertEqual(self.invoke('alarms')['seconds'], [-3600])
        for n in ('-1','0.1','x','9'*30):
            self.assertIn('nonnegative', self.invoke('alarms','--alarm-min', n, code=2)['error'])

    def test_overlap(self):
        for mode, expected in [('duplicate',1), ('adjacent',-1), ('allow',-1)]:
            out = self.invoke('slot','2027-06-15T11:00',mode)
            self.assertEqual(out['index'], expected)
            self.assertTrue(out['start'].endswith('+08:00'))
        self.assertEqual(self.invoke('slot','2027-06-15T11:00','block',code=3)['status'], 'conflict_detected')

    def test_range(self):
        for end in ('09:00','10:00'):
            self.assertEqual(self.invoke('slot','2027-06-15T'+end,'allow',code=2)['error'], 'end_must_follow_start')

    def test_redaction(self):
        for group in ('calendars', 'lists'):
            for source in ('name' + chr(64) + 'invalid.test', 'https://invalid.test/private', 'Feed HTTP://invalid.test/a'):
                self.assertEqual(self.invoke('redact', source, group)[group][0]['source'], '[redacted]')
            self.assertEqual(self.invoke('redact', 'iCloud', group)[group][0]['source'], 'iCloud')

    def test_meeting_notes(self):
        notes = 'Join https://invalid.test/a?x=1&y=2#meet\nHTTP://invalid.test/b'
        row = self.invoke('notes', notes)
        self.assertEqual(row['event']['notes'], notes)
        self.assertEqual(row['events'][0]['notes'], notes)

    def test_delete_policy(self):
        for kind in ('event', 'reminder'):
            for auth in (0, 1, 2, 4):
                self.assertEqual(self.invoke('auth', str(auth), kind, code=2)['error'], kind + '_full_access_required')
            for flags in ([], ['--dry-run'], ['--dry-run'] * 2, ['--dry']):
                p = subprocess.run([self.binary, 'delete', kind, *flags], env=self.env, capture_output=True, timeout=10)
                self.assertEqual(p.stderr, b'' if flags else b'removed')
                if flags and flags != ['--dry-run']:
                    self.assertEqual(p.returncode, 2)
                    continue
                self.assertEqual(p.returncode, 0)
                row = {kind + '_id': 'synthetic'}
                self.assertEqual(json.loads(p.stdout), {'status': 'dry_run', kind: row} if flags else
                                 {'status': 'deleted', **row})

    def test_legacy_rejects_before_automation(self):
        p = subprocess.run(['osascript',SCRIPTS/'archive_old_events.scpt','90','Outside'], env=self.env, capture_output=True, timeout=5)
        self.assertEqual(json.loads(p.stdout)['error'], 'calendar_forbidden')
        self.assertEqual(p.returncode, 2)
        for cmd in (['sh',SCRIPTS/'archive-calendar.sh','Outside'], ['python3',SCRIPTS/'archive_old_events.py','90','Outside']):
            self.assertEqual(subprocess.run(cmd, env=self.env, capture_output=True, timeout=3).returncode, 2)

    def test_reminder_scope(self):
        self.assertEqual(self.invoke('reminder', 'Tasks', 'local')['id'], '0')
        for sources in [('readonly',), ('local', 'dav')]:
            self.assertEqual(self.invoke('reminder', 'Tasks', *sources, code=2)['error'], 'calendar_missing_or_ambiguous')
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.json'
            config.write_text(json.dumps({'allowed_reminder_lists': ['Tasks']}))
            self.env = dict(self.env, CALENDAR_MANAGER_CONFIG=str(config))
            self.assertEqual(self.invoke('reminder', 'Tasks', 'dav')['id'], '0')
            self.assertEqual(self.invoke('reminder', 'tasks', 'dav', code=2)['error'], 'reminder_list_forbidden')
