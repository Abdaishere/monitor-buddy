"""The face's statuses from real causes, and their order: docs/HANDOVER.md §7.4."""
from datetime import timedelta

from conftest import odoo_data, pc_state


def status(b, mark):
    """The status the face last changed to since `mark`, as 'N CAPTION'."""
    lines = [line[len('mood: status '):] for line in b.log_since(mark).split('\n') if line.startswith('mood: status ')]
    return lines[-1] if lines else None


def test_on_air_while_the_microphone_records(at_work, golden):
    """The microphone goes on: ON AIR with the time in the meeting; off: back to normal, the minutes counted."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.state(**pc_state(mic=True))
    b.run(2)
    assert status(b, mark).startswith('11 IN A MEETING')
    assert b.page() == 0, 'the status holds the face'
    for _ in range(9):          # the laptop sends its state every minute at least
        b.run(20)
        b.state(**pc_state(mic=True))
    golden('face_on_air', b.shot())
    b.state(**pc_state(mic=False))
    b.run(2)
    assert status(b, mark).startswith('0')
    assert 170 <= b.read_json('/day.json')['meet'] <= 190


def test_meeting_soon_and_join(at_work, golden):
    """From 5 min before a meeting: MEETING IN n MIN; a tap asks the laptop to open its link."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.odoo(**odoo_data(b, dev=False, meetings=[('Weekly sync', 8, 30)]))
    meeting = [['Weekly sync', b.true_ms // 1000 + 480, b.true_ms // 1000 + 480 + 1800]]

    def minute():
        b.run(60)
        b.state(**pc_state())
        b.odoo(**odoo_data(b, dev=False, m=meeting))

    minute()
    minute()
    assert status(b, mark) is None, 'six minutes ahead is too early'
    minute()
    b.run(2)
    assert status(b, mark) == '12 MEETING IN 5 MIN', status(b, mark)
    golden('face_meeting_soon', b.shot())
    b.tap()
    assert 'tap: join the meeting' in b.log_since(mark)
    golden('face_meeting_opening_link', b.shot())
    assert b.status_bits() & 4, 'the next ping answer asks the laptop to join'
    assert not b.status_bits() & 4
    for _ in range(4):
        minute()
    b.run(35)
    golden('face_meeting_now', b.shot())
    minute()
    minute()
    assert status(b, mark).startswith('0'), 'a minute after the start the warning ends'


def test_lunch_and_away(make_buddy, golden):
    """Locked between 12:00 and 14:00: LUNCH BREAK; locked at another time: AWAY."""
    from mbsim import MONDAY_8AM
    b = make_buddy(when=MONDAY_8AM.replace(hour=12, minute=20))
    b.run(12)
    b.state(**pc_state())
    b.run(40)
    mark = b.mark()
    b.state(**pc_state(locked=True))
    b.run(2)
    assert status(b, mark) == '2 LUNCH BREAK'
    golden('face_lunch', b.shot())
    b.run_until('14:01', each=lambda: b.state(**pc_state(locked=True)), step_s=50)
    b.run(2)
    assert status(b, mark) == '3 AWAY'
    golden('face_away', b.shot())
    b.state(**pc_state(locked=False))
    b.run(2)
    assert status(b, mark) == '23 OH! HI', 'back after 10 minutes or more: a welcome for 3 s'
    b.run(4)
    assert status(b, mark).startswith('0')


def test_claude_needs_you_then_done(at_work, golden):
    """A Claude Code session waits: CLAUDE NEEDS YOU with its folder; it finishes: CLAUDE DONE."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.state(**pc_state(claude=1, at='monitor-buddy'))
    b.run(2)
    assert status(b, mark) == '9 CLAUDE NEEDS YOU'
    golden('face_claude_needs', b.shot())
    b.run(2.1)
    golden('face_claude_needs_project', b.shot())
    b.state(**pc_state(claude=2, at='monitor-buddy'))
    b.run(2)
    assert status(b, mark) == '10 CLAUDE DONE'
    golden('face_claude_done', b.shot())
    b.state(**pc_state(claude=0))
    b.run(2)
    assert status(b, mark).startswith('0')


def test_ci_red_then_green_plays_the_animation(at_work, golden):
    """A failing pull request: CI RED: n; the last one passes: the ci-green animation plays for 7 s."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.state(**pc_state(prs_failing=2))
    b.run(2)
    assert status(b, mark) == '5 CI RED: 2'
    golden('face_ci_red', b.shot())
    b.state(**pc_state(prs_failing=0))
    b.run(1.5)
    assert status(b, mark).startswith('0')
    green = b.shot()
    golden('gif_ci_green', green)
    b.run(8)
    after = b.shot()
    golden('face_after_ci_green', after)
    from mbsim import diff
    assert diff(green, after)[0] > 2000, 'the animation covered the face, then left'


def test_log_your_hours_nudge(at_work, golden):
    """A weekday with the day before under half the hours: LOG <DAY>'S HOURS."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.odoo(**odoo_data(b, before=2.0, dev=False))
    b.run(2)
    assert status(b, mark) == "4 LOG FRIDAY'S HOURS"
    golden('face_log_hours', b.shot())
    b.odoo(**odoo_data(b, before=7.5, dev=False))
    b.run(2)
    assert status(b, mark).startswith('0')


def test_locked_in_on_a_development_task(at_work, golden):
    """A task in a development stage: LOCKED IN."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.odoo(**odoo_data(b, dev=True))
    b.run(2)
    assert status(b, mark) == '6 LOCKED IN'
    golden('face_locked_in', b.shot())


def test_status_priority(at_work):
    """Higher statuses win: on air over Claude over CI red over locked in, and each returns when the one above ends."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.odoo(**odoo_data(b, dev=True))
    b.state(**pc_state(prs_failing=1))
    b.run(2)
    assert status(b, mark) == '5 CI RED: 1'
    b.state(**pc_state(prs_failing=1, claude=1, at='odoo'))
    b.run(2)
    assert status(b, mark) == '9 CLAUDE NEEDS YOU'
    b.state(**pc_state(prs_failing=1, claude=1, at='odoo', mic=True))
    b.run(2)
    assert status(b, mark).startswith('11 IN A MEETING')
    b.double_knock()
    assert status(b, mark).startswith('15 ')
    b.run(15)
    b.state(**pc_state(prs_failing=1, claude=1, at='odoo', mic=True))
    b.run(1)
    assert status(b, mark).startswith('11 IN A MEETING')
    b.state(**pc_state(prs_failing=1, claude=1, at='odoo'))
    b.run(2)
    assert status(b, mark) == '9 CLAUDE NEEDS YOU'
    b.state(**pc_state(prs_failing=1))
    b.run(2)
    assert status(b, mark) == '5 CI RED: 1'
    b.state(**pc_state())
    b.run(9)
    assert status(b, mark) == '6 LOCKED IN'


def test_stale_laptop_state_is_dropped(at_work):
    """With no word from the laptop for 3 minutes its state is forgotten: CI RED goes away."""
    b = at_work
    b.show_page(0)
    mark = b.mark()
    b.state(**pc_state(prs_failing=2))
    b.run(2)
    assert status(b, mark) == '5 CI RED: 2'
    b.run(200)
    assert status(b, mark).startswith('0')


def test_full_day_of_hours_plays_the_animation(at_work, golden):
    """Odoo hours reach the day's 8: the full-day animation plays."""
    b = at_work
    b.show_page(1)
    b.odoo(**odoo_data(b, hours=7.9, dev=False))
    b.run(2)
    before = b.shot()
    b.odoo(**odoo_data(b, hours=8.1, dev=False))
    b.run(1.5)
    from mbsim import diff
    assert diff(before, b.shot())[0] > 2000, 'the animation covers the clock'
    golden('gif_full_day', b.shot())
    b.run(10)


def test_focus_done_animation_after_25_minutes(at_work):
    """A focus session of 25 min or more ends with the focus-done animation and counts for the day."""
    b = at_work
    b.show_page(0)
    b.lay_flat()
    for _ in range(26):
        b.run(60)
        b.state(**pc_state())
    b.stand_up()
    b.run(1.5)
    playing = b.shot()
    b.run(9)
    from mbsim import diff
    assert diff(playing, b.shot())[0] > 2000, 'the focus-done animation played over the face'
    day = b.read_json('/day.json')
    assert 1550 <= day['focus'] <= 1570 and day['sessions'] == 1


def test_screensaver_after_30_minutes_away(at_work):
    """AWAY for 30 minutes starts the bounce screensaver; unlocking stops it."""
    b = at_work
    mark = b.mark()
    for _ in range(31):
        b.state(**pc_state(locked=True))
        b.run(60)
    assert status(b, mark) == '3 AWAY'
    face = b.shot()
    b.state(**pc_state(locked=True))
    b.run(30)
    from mbsim import diff
    saver = b.shot()
    assert diff(face, saver)[0] > 500
    b.state(**pc_state(locked=False))
    b.run(2)
    assert status(b, mark) == '23 OH! HI', 'back after 10 minutes or more: a welcome for 3 s'
    b.run(4)
    assert status(b, mark).startswith('0')


def test_notice_from_buddy_say(at_work, golden):
    """buddy-say: the line shows over any page for 20 s; a tap puts it away."""
    b = at_work
    b.show_page(1)
    assert b.say('Deploy finished: all 212 tests pass on staging')
    b.run(1)
    golden('notice', b.shot())
    b.run(21)
    b.say('Second notice')
    b.run(1)
    with_notice = b.shot()
    b.tap()
    from mbsim import diff
    assert diff(with_notice, b.shot())[0] > 500, 'the tap put the notice away'


def test_demo_statuses_match_the_guide(at_work, golden):
    """STATE demo forces each status, as the guide's screenshots are taken."""
    b = at_work
    b.show_page(0)
    for number in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16):
        b.show_page(0)          # demo mode never holds the face
        b.state(**pc_state(demo=number))
        b.run(2)
        golden('demo_status_%02d' % number, b.shot())
    b.state(**pc_state(demo=0))


# ── Out of office: Odoo time off, and a work day without the laptop ─────────

def statuses(b, mark):
    """Every status the face changed to since `mark`, as 'N CAPTION'."""
    return [line[len('mood: status '):] for line in b.log_since(mark).split('\n') if line.startswith('mood: status ')]


def at_desk(make_buddy, hour=9, minute=0, days=0, off=None, laptop=True, **options):
    """A Buddy booted on a weekday morning (Monday 5 January 2026 plus `days`), the laptop there once."""
    from mbsim import MONDAY_8AM
    b = make_buddy(when=MONDAY_8AM.replace(hour=hour, minute=minute) + timedelta(days=days), **options)
    b.run(12)
    if laptop:
        b.state(**pc_state())
    extra = {} if off is None else {'off': off}
    b.odoo(**odoo_data(b, dev=False, **extra))
    b.run(40)          # the morning briefing
    return b


def wednesday_evening():
    from mbsim import DUBAI
    from datetime import datetime
    return int(datetime(2026, 1, 7, 18, 0, tzinfo=DUBAI).timestamp())


def test_work_from_home_when_the_laptop_stays_away(make_buddy, golden):
    """A work day, a time-off list but none today, no laptop by 30 minutes after work starts: WORK FROM HOME."""
    b = at_desk(make_buddy, off=[], laptop=False)
    mark = b.mark()
    b.run(28 * 60)
    assert not any(s.startswith('26') for s in statuses(b, mark))
    b.run(3 * 60)
    assert status(b, mark) == '26 WORK FROM HOME', status(b, mark)
    assert b.page() == 0, 'the status holds the face'
    golden('face_work_from_home', b.shot())
    b.state(**pc_state())
    b.run(2)
    assert not status(b, mark).startswith('26'), 'the laptop is back'


def test_on_vacation_with_the_day_back(make_buddy, golden):
    """Vacation until Wednesday evening, the laptop gone: ON VACATION, back on Thursday."""
    b = at_desk(make_buddy, off=None)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['v', now - 3600, wednesday_evening()]]))
    mark = b.mark()
    b.run(31 * 60)
    assert status(b, mark) == '27 ON VACATION', status(b, mark)
    golden('face_on_vacation', b.shot())


def on_vacation(make_buddy, **options):
    """A Buddy showing ON VACATION: vacation all day, the laptop on the desk and locked."""
    b = at_desk(make_buddy, hour=10, **options)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['v', now - 60, now + 8 * 3600]]))
    b.state(**pc_state(locked=True))
    b.run(2)
    return b


def straw(pixel):
    red, green, blue = pixel[:3]
    return red > 200 and 160 < green < 215 and 85 < blue < 135


def test_the_sun_hat_stays_on_the_screen(make_buddy):
    """Eyes lifted by a lean: the hat's crown still ends below the top edge."""
    b = on_vacation(make_buddy)
    for lean in (0.45, -0.45):
        b.pull(lean, -0.9, 0)
        for _ in range(20):
            b.run(0.1)
            image = b.shot()
            assert not any(straw(image.getpixel((x, y))) for y in (0, 1) for x in range(image.width)), 'the crown runs off the top'


def test_the_offline_hint_reads_over_the_hat(make_buddy):
    """Wi-Fi gone on vacation: WIFI OFFLINE is printed on a dark strip, not on the straw."""
    b = on_vacation(make_buddy)
    b.wifi_down()
    b.run(20)
    assert b.status_line()['wifi'] == 'down'
    image = b.shot()
    left = (image.width - 12 * 6) // 2
    box = [image.getpixel((x, y))[:3] for y in range(6, 14) for x in range(left, left + 12 * 6)]
    assert any(140 <= red <= 160 and red == blue for red, _, blue in box), "the hint is there"
    assert not any(straw(pixel) for pixel in box)


def test_the_sun_turns_smoothly_after_weeks_up(make_buddy):
    """24 days after a restart the sun still turns a little every frame, as on the first day."""
    b = on_vacation(make_buddy, uptime_ms=2**31)
    looks = set()
    for _ in range(30):
        b.run(0.033)
        looks.add(b.shot().crop((0, 0, 40, 28)).tobytes())
    assert len(looks) >= 15, len(looks)


def test_on_leave_while_the_laptop_is_locked(make_buddy, golden):
    """Other time off with the laptop on the desk, locked: ON LEAVE at once."""
    b = at_desk(make_buddy, hour=10)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['l', now - 60, now + 8 * 3600]]))
    mark = b.mark()
    b.state(**pc_state(locked=True))
    b.run(2)
    assert status(b, mark) == '28 ON LEAVE', status(b, mark)
    golden('face_on_leave', b.shot())


def test_sick_leave_with_the_day_back(make_buddy, golden):
    """Sick leave with the laptop on the desk, locked: SICK LEAVE, back the next work day."""
    b = at_desk(make_buddy, hour=10)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['s', now - 60, now + 8 * 3600]]))
    mark = b.mark()
    b.state(**pc_state(locked=True))
    b.run(2)
    assert status(b, mark) == '29 SICK LEAVE', status(b, mark)
    golden('face_sick_leave', b.shot())


def test_the_sick_face_shivers(make_buddy):
    """The pale eyes shake from side to side: their left edge turns back several times a second."""
    b = at_desk(make_buddy, hour=10)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['s', now - 60, now + 8 * 3600]]))
    b.state(**pc_state(locked=True))
    b.run(2)
    edges = []
    for _ in range(36):
        b.run(0.033)
        image = b.shot()
        pale = [x for y in range(70, 110, 4) for x in range(160) if (lambda r, g, bl: g > 200 and r < 220 and bl < 200)(*image.getpixel((x, y)))]
        if pale:
            edges.append(min(pale))
    moves = [after - before for before, after in zip(edges, edges[1:]) if after != before]
    turns = sum(1 for one, two in zip(moves, moves[1:]) if (one > 0) != (two > 0))
    assert turns >= 3, edges


def test_birthday_leave_is_a_party(make_buddy, golden):
    """Birthday leave, the laptop locked: the party face."""
    b = at_desk(make_buddy, hour=10)
    now = b.true_ms // 1000
    b.odoo(**odoo_data(b, dev=False, off=[['b', now - 60, now + 8 * 3600]]))
    mark = b.mark()
    b.state(**pc_state(locked=True))
    b.run(2)
    assert status(b, mark) == '30 BIRTHDAY LEAVE', status(b, mark)
    golden('face_birthday_leave', b.shot())


def test_locked_without_time_off_is_still_away(make_buddy):
    """A time-off list with nothing today: a locked laptop is AWAY, as before."""
    b = at_desk(make_buddy, hour=10, off=[])
    mark = b.mark()
    b.state(**pc_state(locked=True))
    b.run(2)
    assert status(b, mark) == '3 AWAY', status(b, mark)


def test_time_off_survives_a_restart_and_an_odoo_packet_without_it(make_buddy):
    """The list is kept in flash; a packet without `off` leaves it; an empty one clears it."""
    b = at_desk(make_buddy)
    now = b.true_ms // 1000
    off = [['v', now - 3600, wednesday_evening()], ['s', now + 86400, now + 90000], ['b', now + 90000, now + 95000]]
    b.odoo(**odoo_data(b, dev=False, off=off))
    b.run(1)
    assert b.read_json('/off.json') == off
    b.odoo(**odoo_data(b, dev=False))
    b.run(1)
    assert b.read_json('/off.json') == off
    b.power_cycle()
    b.run(12)
    mark = b.mark()
    b.run(31 * 60)
    assert status(b, mark) == '27 ON VACATION', status(b, mark)
    b.odoo(**odoo_data(b, dev=False, off=[]))
    b.run(2)
    assert status(b, mark) == '26 WORK FROM HOME', status(b, mark)


def test_no_sign_without_a_list(make_buddy):
    """A Buddy that never got a time-off list (no Chrome extension) keeps its old ways."""
    b = at_desk(make_buddy, hour=10)
    mark = b.mark()
    b.run(31 * 60)
    assert not any(s.startswith(('26', '27', '28', '29', '30')) for s in statuses(b, mark)), statuses(b, mark)


def test_no_sign_after_work_or_on_the_weekend(make_buddy):
    """WORK FROM HOME ends at the end of the work day, and a Saturday has none."""
    b = at_desk(make_buddy, hour=16, minute=20, off=[], laptop=False)
    assert status(b, 0) == '26 WORK FROM HOME', status(b, 0)
    b.run_until('17:01', step_s=300)
    b.run(2)
    assert not status(b, 0).startswith('26'), status(b, 0)
    b = at_desk(make_buddy, hour=10, days=5, off=[], laptop=False)
    mark = b.mark()
    b.run(31 * 60)
    assert not any(s.startswith('26') for s in statuses(b, mark)), statuses(b, mark)


def test_no_work_from_home_on_a_day_the_laptop_came(make_buddy):
    """The laptop was there this morning, then away two hours (lunch, a meeting, asleep): not a day at home."""
    b = at_desk(make_buddy, off=[])
    mark = b.mark()
    b.run(2 * 3600)
    assert not any(s.startswith('26') for s in statuses(b, mark)), statuses(b, mark)
