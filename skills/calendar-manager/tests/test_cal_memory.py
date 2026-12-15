"""Offline CLI and deterministic storage regressions for calendar preferences."""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'cal_memory.py'
EXAMPLE = (ROOT / 'examples' / 'memory.example.json').resolve()
sys.path.insert(0, str(SCRIPT.parent))
import cal_memory as memory

TODAY = '2028-02-29'
ADD = ('upsert', '--slot', 'places', '--key', 'Hall', '--value', 'East')
DROP = ('forget', '--slot', 'places', '--key', 'Hall')
WRITES = (ADD, DROP, ('prune',), ('show', '--prune'))


def snapshot(path):
    info = path.stat()
    return path.read_bytes(), info.st_ino, info.st_mtime_ns


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.home / '.agents/private/calendar-manager/memory.json'
        self.env = {'HOME': str(self.home), 'PATH': os.environ['PATH']}

    def call(self, *args, error=None, text=False, process=False):
        argv = [str(SCRIPT), *map(str, args)]
        if process:
            result = subprocess.run([sys.executable, '-B', *argv], text=True, capture_output=True,
                                    env=self.env, cwd=self.home, timeout=10)
            self.assertEqual(result.stderr, '')
            code, output = result.returncode, result.stdout
        else:
            with patch.dict(os.environ, self.env, clear=True), patch.object(sys, 'argv', argv), redirect_stdout(StringIO()) as stream:
                code = memory.main()
                output = stream.getvalue()
        self.assertEqual(code, 2 if error else 0, output)
        if text:
            return output
        data = json.loads(output)
        self.assertEqual(data.get('error'), error)
        return data

    def test_missing_is_read_only(self):
        self.assertEqual(self.call('show', process=True)['total_entries'], 0)
        self.assertEqual(self.call('show', '--prune')['pruned_count'], 0)
        self.assertEqual(self.call('prune', process=True)['remaining_entries'], 0)
        self.assertEqual(self.call(*DROP, process=True)['status'], 'not_found')
        self.assertIn('## seasonal', self.call('export-md', text=True, process=True))
        self.assertEqual(list(self.home.iterdir()), [])

    def test_modes_and_display_key(self):
        self.assertEqual(self.call(*ADD, process=True)['status'], 'created')
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        for directory in self.path.parents[:3]:
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        result = self.call(*ADD[:4], ' hALL ', '--value', ' West ', process=True)
        self.assertEqual(result, dict(status='updated', key='hALL', value='West', slot='places', total_entries=1))
        self.assertEqual(self.call('show')['slots']['places'][0]['key'], 'hALL')

    def test_seeded_idempotence(self):
        rng = random.Random(385)
        for i in range(32):
            key = rng.choice(('Straße', 'STRASSE', 'strasse')) + ' ' * rng.randint(1, 7) + 'Hall'
            cmd = (*ADD[:4], key, '--value', str(i))
            result = self.call(*cmd, '--today', TODAY)
            self.assertEqual(result['status'], 'updated' if i else 'created')
            self.assertEqual(result['total_entries'], 1)
            before = snapshot(self.path)
            self.assertEqual(self.call(*cmd, '--today', '2028-03-01')['status'], 'unchanged')
            self.assertEqual(snapshot(self.path), before)
        self.assertEqual(self.call(*DROP[:-1], 'STRASSE Hall')['status'], 'deleted')
        before = snapshot(self.path)
        self.assertEqual(self.call(*DROP)['status'], 'not_found')
        self.assertEqual(snapshot(self.path), before)

    def test_expiration_and_pruning(self):
        self.call(*ADD)
        for end in ('2028-02-28', TODAY, '2028-03-01'):
            self.call('upsert', '--slot', 'seasonal', '--key', end, '--value', 'Morning',
                      '--today', '2028-01-01', '--expires', end)
        before = snapshot(self.path)
        summary = self.call('show', '--today', TODAY)
        self.assertEqual((summary['expired_pending'], summary['total_entries']), (1, 3))
        md = self.call('export-md', '--today', TODAY, text=True)
        self.assertNotIn('2028-02-28', md)
        self.assertIn(TODAY, md)
        self.assertEqual(snapshot(self.path), before)
        self.assertEqual(self.call('show', '--prune', '--today', TODAY)['pruned_count'], 1)
        self.assertEqual(self.call('show', '--today', TODAY)['expired_pending'], 0)
        result = self.call('prune', '--today', '2028-03-01')
        self.assertEqual(result, dict(status='pruned', pruned_count=1, pruned_keys=[TODAY], remaining_entries=2))
        before = snapshot(self.path)
        for cmd in (('show', '--prune'), ('prune',)):
            self.assertEqual(self.call(*cmd, '--today', '2028-03-01')['pruned_count'], 0)
            self.assertEqual(snapshot(self.path), before)

    def test_seeded_date_boundaries(self):
        rng = random.Random(385)
        seasonal = ('upsert', '--slot', 'seasonal', *ADD[3:])
        self.call(*seasonal, error='invalid_expiration')
        self.call(*ADD, '--expires', TODAY, error='invalid_expiration')
        for bad in ('', '20280229', '2028-W01-2', '2028-2-29', '2027-02-29', '2100-02-29', '0000-01-01', TODAY+'\n'):
            self.call(*seasonal, '--expires', bad, error='invalid_input')
            self.call('show', '--today', bad, error='invalid_input')
        self.assertFalse(self.path.exists())
        for end in [date(2000, 2, 29), date(2099, 12, 31)] + [date.fromordinal(rng.randrange(2, 3000000)) for _ in range(8)]:
            for delta in (-1, 0, 1):
                with self.subTest(end=end, delta=delta):
                    now = end + timedelta(days=delta)
                    before = snapshot(self.path) if self.path.exists() else None
                    self.call(*seasonal, '--expires', end, '--today', now, error='already_expired' if delta > 0 else None)
                    if delta > 0:
                        self.assertEqual(snapshot(self.path), before)
                    self.assertEqual(self.call('show', '--today', now)['expired_pending'], int(delta > 0))

    def test_timezone_precedence(self):
        config = self.home / 'policy.json'
        self.env['CALENDAR_MANAGER_CONFIG'] = str(config)
        for value, expected in [('Pacific/Kiritimati', 'Pacific/Kiritimati'), ('bad/zone', 'UTC')]:
            config.write_text(json.dumps({'timezone': value}))
            with patch.dict(os.environ, self.env, clear=True), patch.object(memory, 'datetime') as clock:
                memory.today(None, config)
                self.assertEqual(str(clock.now.call_args.args[0]), expected)
        self.env['CALENDAR_MANAGER_TIMEZONE'] = 'bad/zone'
        self.call(*ADD, error='invalid_timezone', process=True)
        self.assertFalse(self.path.exists())
        self.call(*ADD, '--today', TODAY)
        self.assertEqual(self.call('show', '--today', TODAY)['slots']['places'][0]['updated_at'], TODAY)

    def test_seeded_capacity_and_text_budget(self):
        rng = random.Random(385)
        for i in range(80):
            slot = rng.choice(memory.SLOTS)
            extra = ('--expires', TODAY) if slot == 'seasonal' else ()
            result = self.call('upsert', '--slot', slot, '--key', i, '--value', '界'*240, '--today', TODAY, *extra)
            self.assertEqual(result['total_entries'], i+1)
        result = self.call('upsert', '--slot', slot, '--key', '79', '--value', 'West', '--today', TODAY, *extra)
        self.assertEqual((result['total_entries'], result['status']), (80, 'updated'))
        before = snapshot(self.path)
        self.assertEqual(self.call(*ADD, error='memory_limit_reached'), dict(error='memory_limit_reached', limit=80))
        text = self.call('show', '--format', 'text', '--today', TODAY, text=True)
        self.assertEqual(text.splitlines()[0], '# Calendar Memory (preferences only; never grants permissions)')
        self.assertLessEqual(len(text.encode()), 2048)
        self.assertEqual(snapshot(self.path), before)

    def test_text_boundaries(self):
        for field, limit in ((4, 80), (6, 240)):
            for value in ('', ' ', 'a\tb', '\na', 'b\r', 'a\x00', 'a\x7f', 'x'*(limit+1)):
                cmd = list(ADD)
                cmd[field] = value
                self.call(*cmd, error='invalid_input')
        self.assertFalse(self.path.exists())
        self.call(*ADD[:4], 'x'*80, '--value', 'y'*240)

    def test_sensitive_input_and_persisted_data(self):
        samples = {
            'identity': ['999999' + '20000101' + '123X'], 'phone': ['139' + '0'*8],
            'email': ['alice@example.com'], 'app_password': ['-'.join(['AbCd']*4)],
            'uri': [s+'sample' for s in ('HTTP://', 'https://', 'caldav://', 'file://', 'op://', 'MailTo:')],
            'credential': ['BEGIN '+'RSA PRIVATE KEY'] + [s+'a'*13 for s in (
                'ghp_', 'gho_', 'ghu_', 'ghs_', 'ghr_', 'github_pat_', 'sk-', 'xoxb-', 'xoxa-', 'xoxp-',
                'xoxr-', 'xoxs-', 'Bearer ', 'Basic ', 'password=', 'passwd:', 'app_password=', 'secret:',
                'api_key=', 'access_token:')],
        }
        self.call(*ADD)
        valid = self.path.read_bytes()
        for reason, values in samples.items():
            for value in values:
                for field, index in (('key', 4), ('value', 6)):
                    with self.subTest(reason=reason, field=field):
                        cmd = list(ADD)
                        cmd[index] = value
                        before = snapshot(self.path)
                        expected = dict(error='sensitive_content_rejected', reason=reason)
                        self.assertEqual(self.call(*cmd, error=expected['error']), expected)
                        self.assertEqual(snapshot(self.path), before)
                        data = json.loads(valid)
                        data['slots']['places'][0][field] = value
                        self.path.write_text(json.dumps(data))
                        before = snapshot(self.path)
                        self.assertEqual(self.call('show', '--prune', error=expected['error']), expected)
                        self.assertEqual(snapshot(self.path), before)
                        self.path.write_bytes(valid)

    def test_paths_and_priority(self):
        self.env['CALENDAR_MANAGER_MEMORY'] = '~/other.json'
        self.call(*ADD, '--memory-file', self.path, process=True)
        self.assertTrue(self.path.exists())
        self.call(*ADD)
        self.assertTrue((self.home / 'other.json').exists())
        config = self.home / 'policy.json'
        config.write_text('{}')
        self.env['CALENDAR_MANAGER_CONFIG'] = str(config)
        link = self.home / 'link'
        link.symlink_to(self.path)
        alias = self.home / 'alias'
        alias.hardlink_to(config)
        before = snapshot(config)
        for target in ('', 'relative', '~/../x\x00', self.home, link, config, alias, self.home / 'config.json'):
            for cmd in (('show',), ('export-md',), *WRITES):
                self.call(*cmd, '--memory-file', target, error='invalid_memory_path')
        self.assertEqual(snapshot(config), before)
        self.env['CALENDAR_MANAGER_MEMORY'] = ''
        self.call('show', error='invalid_memory_path', process=True)

    def test_example_and_skill_write_guard(self):
        before = snapshot(EXAMPLE)
        args = ('--memory-file', EXAMPLE, '--today', '2027-06-30')
        self.assertEqual(self.call('show', *args, process=True)['total_entries'], 4)
        md = self.call('export-md', *args, text=True, process=True)
        for phrase in ('preferences only', 'never grants permissions', 'untrusted data', *memory.SLOTS):
            self.assertIn(phrase, md)
        alias = self.home / 'inside'
        alias.symlink_to(EXAMPLE.parent)
        for cmd in WRITES:
            self.call(*cmd, '--memory-file', alias / EXAMPLE.name, error='invalid_memory_path')
        self.assertEqual(snapshot(EXAMPLE), before)

    def test_seeded_corruption_never_replaced(self):
        self.call(*ADD)
        raw = self.path.read_bytes()
        rng = random.Random(385)
        cases = [raw[:rng.randrange(len(raw)-2)] for _ in range(12)]
        cases += [b'\xff', b'[]', raw.replace(b'"version":', b'"version":1,"version":'),
                  raw.replace(b'"key":', b'"key":"A","key":')]
        for field, value in [('version', True), ('version', 1.0), ('extra', 1), ('slots', []),
                             ('slots.other', []), ('slots.seasonal', {}), ('slots.places', [None]),
                             ('slots.places.0.extra', 1), ('slots.places.0.key', ' Hall'),
                             ('slots.places.0.value', False), ('slots.places.0.updated_at', '2027-02-29'),
                             ('slots.places.0.expires_at', TODAY)]:
            data = json.loads(raw)
            obj = data
            *parts, name = field.split('.')
            for part in parts:
                obj = obj[0] if part == '0' else obj[part]
            obj[name] = value
            cases.append(json.dumps(data).encode())
        for count in (2, 81):
            data = json.loads(raw)
            entry = data['slots']['places'][0]
            data['slots']['places'] = [dict(entry, key=str(i) if count == 81 else 'Hall') for i in range(count)]
            cases.append(json.dumps(data).encode())
        for index, bad in enumerate(cases):
            with self.subTest(index=index):
                self.path.write_bytes(bad)
                before = snapshot(self.path)
                for cmd in (('show',), *WRITES):
                    self.call(*cmd, error='invalid_memory_file')
                    self.assertEqual(snapshot(self.path), before)

    def test_failed_replace_preserves_original_and_cleans_temp(self):
        self.call(*ADD)
        before = snapshot(self.path)
        with patch.object(os, 'replace', side_effect=OSError):
            self.call(*DROP, error='memory_io_error')
        self.assertEqual(snapshot(self.path), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
