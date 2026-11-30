import json
import os
import stat
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

import buddy_link as bl


def every_5_s(start, end, *unlocked):
    """The helper's looks at the lock from `start` to `end`, as (when, locked):
    unlocked inside the (from, to) spans given."""
    when, end = datetime.fromisoformat(start), datetime.fromisoformat(end)
    spans = [(datetime.fromisoformat(begin), datetime.fromisoformat(stop)) for begin, stop in unlocked]
    while when <= end:
        yield when, not any(begin <= when < stop for begin, stop in spans)
        when += timedelta(seconds=5)


class Days(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.object(bl, 'DAYS_FILE', os.path.join(folder, 'monitor-buddy', 'days.csv')))

    def follow(self, looks):
        """The days the helper notes over `looks`, started afresh as after a restart."""
        days, look = bl.read_days(), None
        for when, is_locked in looks:
            bl.note_lock(days, look, is_locked, when)
            look = is_locked, when
        return days

    def test_first_unlock_and_last_lock(self):
        days = self.follow(every_5_s('2026-11-20 08:40', '2026-11-20 18:00',
                                     ('2026-11-20 08:47', '2026-11-20 12:30'), ('2026-11-20 13:15', '2026-11-20 17:32')))
        self.assertEqual(bl.day_times(days, datetime(2026, 11, 20, 18)), ['08:47', '17:32', '', ''])
        with open(bl.DAYS_FILE) as file:
            self.assertEqual(file.read(), 'date,arrived,left\n2026-11-20,08:47,17:32\n')
        self.assertEqual(stat.S_IMODE(os.stat(bl.DAYS_FILE).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(bl.DAYS_FILE)).st_mode), 0o700)

    def test_a_lock_after_midnight_counts_for_the_day_before(self):
        days = self.follow(every_5_s('2026-11-19 08:40', '2026-11-20 09:00', ('2026-11-19 08:47', '2026-11-19 17:32'),
                                     ('2026-11-19 22:00', '2026-11-20 01:00'), ('2026-11-20 08:30', '2026-11-20 10:00')))
        self.assertEqual(bl.day_times(days, datetime(2026, 11, 20, 9)), ['08:30', '', '08:47', '01:00'])

    def test_a_restart_keeps_the_arrival(self):
        self.follow(every_5_s('2026-11-20 08:40', '2026-11-20 10:00', ('2026-11-20 08:47', '2026-11-20 11:00')))
        days = self.follow(every_5_s('2026-11-20 10:01', '2026-11-20 11:30', ('2026-11-20 08:47', '2026-11-20 11:00')))
        self.assertEqual(days['2026-11-20'], ['08:47', '11:00'])
        days = self.follow(every_5_s('2026-11-20 11:31', '2026-11-20 12:30', ('2026-11-20 12:00', '2026-11-20 13:00')))
        self.assertEqual(days['2026-11-20'], ['08:47', '11:00'])   # restarted while locked: no lock seen happening

    def test_a_lock_on_the_way_to_sleep_counts_when_it_went_to_sleep(self):
        looks = [(datetime(2026, 11, 20, 17, 59, 55), False), (datetime(2026, 11, 21, 8, 30), True),
                 (datetime(2026, 11, 21, 8, 31), False)]
        days = self.follow(looks)
        self.assertEqual(bl.day_times(days, datetime(2026, 11, 21, 9)), ['08:31', '', '17:59', '17:59'])


class Fit(unittest.TestCase):
    def test_long_titles_give_way(self):
        sessions = [['folder', 0, 1763600000]] * 4
        state = {'locked': False, 'sessions': list(sessions), 'pr_list': [{'t': '#1 ' + 'é' * 47, 's': 1, 'r': 0}] * 4}
        bl.fit(state)
        self.assertLessEqual(len(json.dumps(state)), bl.PACKET_MAX)
        self.assertEqual(state['sessions'], sessions)
        self.assertIn(len(state['pr_list']), (1, 2, 3))



class Locked(unittest.TestCase):
    def test_no_names_while_the_pc_is_locked(self):
        state = {'at': 'acme-shop', 'sessions': [['acme-shop', 1, 1763600000]],
                 'pr_list': [{'t': '#23 acme_documents: portal', 's': 2, 'r': 1}]}
        bl.hide_names(state)
        self.assertEqual(state, {'at': '', 'sessions': [['Claude', 1, 1763600000]], 'pr_list': [{'t': '#23', 's': 2, 'r': 1}]})

    def test_odoo_tasks_and_meetings_lose_their_names(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = os.path.join(folder, 'odoo.json')
        with open(path, 'w') as file:
            json.dump({'o': 3, 't': [[41, 'Client task', 'In Progress']], 'y': ['Other task'],
                       'm': [['Client call', 1763600000, 1763603600, 'https://meet.google.com/abc-defg-hij']]}, file)
        self.enterContext(mock.patch.object(bl, 'ODOO_FILE', path))
        self.enterContext(mock.patch.object(bl, 'google_meetings', return_value=[]))
        line, _, meetings = bl.odoo(hide=True)
        self.assertEqual(json.loads(line), {'o': 3, 't': [[41, 'Task 41', 'In Progress']], 'y': ['A task'],
                                            'm': [['Meeting', 1763600000, 1763603600]]})
        self.assertEqual(meetings[0][3], 'https://meet.google.com/abc-defg-hij')   # the tap still joins


class TimeOff(unittest.TestCase):
    def test_off_reaches_the_odoo_packet_also_with_names_hidden(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = os.path.join(folder, 'odoo.json')
        off = [['v', 1700000000, 1700300000], ['l', 1700400000, 1700430000]]
        with open(path, 'w') as file:
            json.dump({'o': 3, 't': [[41, 'Client task', 'In Progress']], 'off': off}, file)
        self.enterContext(mock.patch.object(bl, 'ODOO_FILE', path))
        self.enterContext(mock.patch.object(bl, 'google_meetings', return_value=[]))
        for hide in (False, True):
            line, _, _ = bl.odoo(hide=hide)
            self.assertEqual(json.loads(line)['off'], off)


class Join(unittest.TestCase):
    def test_known_video_calls_only(self):
        for link in ('https://meet.google.com/abc-defg-hij', 'https://odoo.zoom.us/j/123?pwd=x',
                     'https://teams.microsoft.com/l/meetup-join/19%3a', 'https://www.odoo.com/calendar/join_videocall/Ab12-x'):
            self.assertTrue(bl.joinable(link), link)
        for link in ('https://evil.example/meet.google.com/', 'https://meet.google.com.evil.example/x',
                     'https://meet.google.com@evil.example/', 'http://meet.google.com/abc', 'file:///etc/passwd',
                     'https://www.odoo.com/web/login', 'https://www.odoo.com/calendar/join_videocall/x/../../web'):
            self.assertFalse(bl.joinable(link), link)


if __name__ == '__main__':
    unittest.main()


class Hello(unittest.TestCase):
    def setUp(self):
        self.key = os.urandom(32)
        self.cipher = bl.AESGCM(self.key)

    def hello(self, text, key=None, first=0x40):
        nonce = bytes([first]) + os.urandom(11)
        return nonce + bl.AESGCM(key or self.key).encrypt(nonce, text.encode(), None)

    def test_a_fresh_hello_gives_its_address(self):
        self.assertEqual(bl.hello_address(self.cipher, self.hello('hello 10.0.0.7 1000'), '10.0.0.7', now=1030), '10.0.0.7')

    def test_refused_when_the_sender_is_not_the_address_named(self):
        self.assertIsNone(bl.hello_address(self.cipher, self.hello('hello 10.0.0.7 1000'), '10.0.0.9', now=1000))

    def test_refused_when_old_or_sealed_with_another_key(self):
        self.assertIsNone(bl.hello_address(self.cipher, self.hello('hello 10.0.0.7 1000'), '10.0.0.7', now=1061))
        self.assertIsNone(bl.hello_address(self.cipher, self.hello('hello 10.0.0.7 1000', key=os.urandom(32)), '10.0.0.7', now=1000))

    def test_refused_without_the_hello_nonce_byte(self):
        self.assertIsNone(bl.hello_address(self.cipher, self.hello('hello 10.0.0.7 1000', first=0x80), '10.0.0.7', now=1000))
