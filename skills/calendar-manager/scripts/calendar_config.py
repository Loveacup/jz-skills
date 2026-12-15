"""Private policy shared by the CLI entry points. Never print credential paths."""
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT = '~/.agents/private/calendar-manager/config.json'
MISSING = 'allowed_calendars_not_configured'


class Failure(Exception):
    def payload(self):
        error = {'error': str(self)}
        if str(self) == MISSING:
            error['hint'] = 'Set allowed_calendars in ' + DEFAULT
        return error


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Failure('invalid_config')
    return obj


def names(value):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x or x.strip() != x
                                          or not x.isprintable() for x in value):
        raise Failure('invalid_config')
    if len(set(value)) != len(value):
        raise Failure('invalid_config')
    return tuple(value)


def timezone(name):
    if not isinstance(name, str) or name.startswith(('right/', 'posix/')) or name in ('localtime', 'posixrules'):
        raise Failure('invalid_timezone')
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise Failure('invalid_timezone') from None


@dataclass(frozen=True)
class Config:
    calendars: tuple
    reminders: tuple
    zone: ZoneInfo
    sops_file: str

    def require_calendar(self, name):
        if not self.calendars:
            raise Failure(MISSING)
        if name not in self.calendars:
            raise Failure('calendar_forbidden')

    def encrypted_path(self, override):
        value = self.sops_file if override is None else override
        if not value:
            raise Failure('sops_file_not_configured')
        if not value.startswith(('/', '~/')) or '\0' in value:
            raise Failure('invalid_sops_file')
        return str(Path(value).expanduser())


def load():
    env = os.environ
    path = env.get('CALENDAR_MANAGER_CONFIG', DEFAULT)
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError, RuntimeError):
        raise Failure('invalid_config') from None
    if not isinstance(data, dict) or data.keys() - {'allowed_calendars', 'allowed_reminder_lists', 'timezone', 'sops_file'}:
        raise Failure('invalid_config')
    calendars = names(data.get('allowed_calendars', []))
    if 'CALENDAR_MANAGER_ALLOWED_CALENDARS' in env:
        raw = env['CALENDAR_MANAGER_ALLOWED_CALENDARS'].strip()
        calendars = names([x.strip() for x in raw.split(',')] if raw else [])
    zone = timezone(data.get('timezone', 'UTC'))
    if 'CALENDAR_MANAGER_TIMEZONE' in env:
        zone = timezone(env['CALENDAR_MANAGER_TIMEZONE'])
    secret = env.get('CALENDAR_MANAGER_SOPS_FILE', data.get('sops_file', ''))
    if not isinstance(secret, str):
        raise Failure('invalid_config')
    return Config(calendars, names(data.get('allowed_reminder_lists', [])), zone, secret)


if __name__ == '__main__':
    try:
        config = load()
        if len(sys.argv) > 1:
            config.require_calendar(sys.argv[1])
        print(json.dumps(dict(calendars=config.calendars, reminders=config.reminders, zone=config.zone.key)))
    except Failure as error:
        print(json.dumps(error.payload()))
        sys.exit(2)
