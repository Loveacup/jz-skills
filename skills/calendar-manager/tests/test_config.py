import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import cal_caldav as dav
from calendar_config import DEFAULT, Failure, MISSING, load


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = cls.enterClassContext(tempfile.TemporaryDirectory())

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.home / 'policy.json'
        self.env = {'PATH': os.environ['PATH'], 'HOME': str(self.home),
                    'CALENDAR_MANAGER_CONFIG': str(self.path), 'CALENDAR_MANAGER_CACHE_DIR': self.cache}
        self.enterContext(patch.dict(os.environ, self.env, clear=True))

    def reject(self, command, error, field='error'):
        result = subprocess.run(command, env=self.env, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 2, (command, result.stderr, result.stdout))
        data = json.loads(result.stdout)
        self.assertEqual(data[field], error)
        if error == MISSING:
            self.assertIn(DEFAULT, data['hint'])

    def test_default_file_and_overrides(self):
        del os.environ['CALENDAR_MANAGER_CONFIG']
        self.assertEqual(load().zone.key, 'UTC')
        path = Path(DEFAULT).expanduser()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'allowed_calendars': ['First'], 'timezone': 'Asia/Tokyo',
                                    'allowed_reminder_lists': ['Tasks']}))
        self.assertEqual(load().calendars, ('First',))
        self.assertEqual(load().reminders, ('Tasks',))
        self.assertEqual(load().zone.key, 'Asia/Tokyo')
        os.environ.update(CALENDAR_MANAGER_ALLOWED_CALENDARS='Second, Third', CALENDAR_MANAGER_TIMEZONE='UTC')
        self.assertEqual(load().calendars, ('Second', 'Third'))
        self.assertEqual(load().zone.key, 'UTC')
        os.environ['CALENDAR_MANAGER_ALLOWED_CALENDARS'] = ''
        self.assertEqual(load().calendars, ())

    def test_malformed_policy_seeded(self):
        rng = random.Random(385)
        for value in ('{', '[]', 'null', '{"allowed_calendars":[],"allowed_calendars":["A"]}',
                      '{"allowed_reminder_list":["Tasks"]}', '{"sops_file":false}'):
            self.path.write_text(value)
            with self.assertRaises(Failure):
                load()
        for key in ('allowed_calendars', 'allowed_reminder_lists'):
            for entry in [None, False, 0, {}, [], '', ' ', '\n', 'A ', '\x00', 'A']:
                items = ['A', entry]
                rng.shuffle(items)
                self.path.write_text(json.dumps({key: items}))
                with self.assertRaises(Failure):
                    load()
        for zone in ('', '../UTC', '/UTC', 'Mars/Test', 'localtime', 'UTC+9999', None, True):
            self.path.write_text(json.dumps({'timezone': zone}))
            with self.assertRaisesRegex(Failure, 'invalid_timezone'):
                load()

    def test_exact_names_seeded(self):
        rng = random.Random(8607)
        for _ in range(64):
            name = ''.join(rng.choices('ABcé中-$()', k=rng.randint(1, 24)))
            self.path.write_text(json.dumps({'allowed_calendars': [name]}))
            policy = load()
            self.assertEqual(policy.calendars, (name,))
            for denied in (name + ' ', name[:-1], name + '\x00', name + 'x'):
                with self.assertRaisesRegex(Failure, 'calendar_forbidden'):
                    policy.require_calendar(denied)

    def test_encrypted_path_precedence(self):
        self.path.write_text(json.dumps({'sops_file': '~/config.enc'}))
        with patch.object(subprocess, 'check_output', return_value=json.dumps({
                'ICLOUD_CALDAV_USERNAME': 'test', 'ICLOUD_CALDAV_APP_PASSWORD': 'synthetic'})) as decrypt:
            for env, flags, filename in [(None, [], 'config.enc'), ('~/env.enc', [], 'env.enc'),
                                         ('~/env.enc', ['--sops-file', '~/cli.enc'], 'cli.enc')]:
                if env:
                    os.environ['CALENDAR_MANAGER_SOPS_FILE'] = env
                self.assertEqual(dav.credentials(dav.parse(['discover', '--from-sops', *flags])),
                                 ('test', 'synthetic'))
                self.assertEqual(decrypt.call_args.args[0][-1], str(self.home / filename))

    def test_missing_and_invalid_encrypted_paths(self):
        cmd = [sys.executable, '-B', SCRIPTS / 'cal_caldav.py', 'discover', '--from-sops']
        self.reject(cmd, 'sops_file_not_configured', 'status')
        self.reject(cmd + ['--sops-file', 'relative.enc'], 'invalid_sops_file', 'status')
        self.reject(cmd + ['--timezone', 'Bad/Zone'], 'invalid_timezone', 'status')
        self.path.write_text(json.dumps({'sops_file': '~/private.enc'}))
        self.env['CALENDAR_MANAGER_SOPS_FILE'] = ''
        self.reject(cmd, 'sops_file_not_configured', 'status')

    def test_all_target_entry_points(self):
        for configured in (False, True):
            if configured:
                self.path.write_text(json.dumps({'allowed_calendars': ['Work']}))
            reason = 'calendar_forbidden' if configured else MISSING
            target = ['--calendar', 'Outside']
            for cmd in ('list', 'add', 'update', 'verify', 'delete'):
                self.reject([SCRIPTS / 'cal_eventkit.sh', cmd, *target], reason)
            for cmd in ('list', 'event-create', 'event-get', 'event-update', 'event-delete',
                        'attach-add', 'attach-verify', 'attach-remove'):
                flags = []
                if cmd in ('list', 'event-create'):
                    flags += ['--start', '2027-01-01', '--end', '2027-01-02']
                else:
                    flags += ['--resource', 'test.ics']
                if cmd == 'event-create':
                    flags += ['--title', 'Review']
                if cmd in ('attach-add', 'attach-verify'):
                    flags += ['--file', 'test.pdf']
                if cmd in ('attach-remove', 'attach-verify'):
                    flags += ['--managed-id', 'test']
                self.reject([sys.executable, '-B', SCRIPTS / 'cal_caldav.py', cmd, *target, *flags], reason, 'status')
            self.reject([SCRIPTS / 'archive-calendar.sh', 'Outside'], reason)
            self.reject([sys.executable, '-B', SCRIPTS / 'archive_old_events.py', '90', 'Outside', '--apply'], reason)
            self.reject(['osascript', SCRIPTS / 'archive_old_events.scpt', '90', 'Outside'], reason)

    def test_reminder_entry_points(self):
        self.path.write_text(json.dumps({'allowed_reminder_lists': ['Tasks']}))
        for cmd in ('list', 'add', 'complete', 'delete'):
            self.reject([SCRIPTS / 'cal_eventkit.sh', 'reminders-' + cmd, '--list', 'Outside'],
                        'reminder_list_forbidden')

    def test_empty_override_and_malformed_cli(self):
        self.path.write_text(json.dumps({'allowed_calendars': ['Work']}))
        self.env['CALENDAR_MANAGER_ALLOWED_CALENDARS'] = ''
        for cmd in ([SCRIPTS / 'cal_eventkit.sh', 'list', '--calendar', 'Work'],
                    [SCRIPTS / 'archive-calendar.sh', 'Work'],
                    [sys.executable, '-B', SCRIPTS / 'cal_caldav.py', 'event-get']):
            self.reject(cmd, MISSING)
            with patch.dict(self.env, CALENDAR_MANAGER_TIMEZONE='Bad/Zone'):
                self.reject(cmd, 'invalid_timezone', 'status' if cmd[-1] == 'event-get' else 'error')
