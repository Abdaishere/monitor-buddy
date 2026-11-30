# Out of Office Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On a work day the Buddy says ON VACATION, ON LEAVE or WORK FROM HOME when the laptop is locked or gone, from Odoo time off.

**Architecture:** The Chrome extension adds an `off` list (approved `hr.leave`, next 30 days) to its Odoo summary; `buddy_link.py` already forwards unknown keys in the O message. The firmware keeps the list in LittleFS `/off.json` and picks the status in `updateBuddyMood()` before AWAY. The BACK line comes from a pure function in `lib/persona`.

**Tech Stack:** Chrome MV3 extension JS, Python 3 (unittest), ESP32 Arduino C++ (ArduinoJson 7, LittleFS), PlatformIO native Unity tests, the simulator in `tools/sim` (pytest, golden PNGs).

**Spec:** `docs/superpowers/specs/2026-11-26-out-of-office-design.md`

## Global Constraints

- Captions exactly `WORK FROM HOME`, `ON VACATION`, `ON LEAVE`; small line `BACK <DAY_NAME> <mday> <MON>`, e.g. `BACK MONDAY 1 DEC` (at most 26 characters).
- Statuses: 26 WORK FROM HOME (`MOOD_NORMAL`), 27 ON VACATION (`MOOD_AWAY`), 28 ON LEAVE (`MOOD_AWAY`); all three join `faceHold`.
- Laptop gone = `!pc.known` and 30 minutes (`LAPTOP_AWAY_MS = 30UL * 60UL * 1000UL`) since `pc.at`.
- Work hours = `clockTrusted && personaWorkDay(settings.weekend, now.wday) && now.hour >= settings.work.start && now.hour < settings.work.end`.
- The rule is off until `/off.json` exists. An O message without `off` leaves it; `"off": []` empties it.
- Kind `"v"` when the type name matches `/annual|vacation|holiday/i`, else `"l"`. At most 6 entries. Type names stay on the laptop.
- The link protocol only gains a key: no existing packet changes. No commits: the user commits.
- Shipped text (comments, docs) follows the "say it once" rules: no restating, no absences.

## Review Focus

1. A Buddy that never received `off` (public users, no extension): laptop gone in work hours keeps today's behaviour. Test in Task 2.
2. Laptop at the desk, locked, no time off: AWAY / LUNCH BREAK exactly as before, also with an empty list. Test in Task 2.
3. A half day ending 13:00 local on a work day: BACK names that same day. Test in Task 2 (native).
4. The extension's leave call fails (no access, field renamed): `off` is left out, and the stored list survives. Test in Task 2 (O without `off`).
5. Leave ending on a Friday with a Sat/Sun weekend: BACK names Monday. Test in Task 2 (native).

---

### Task 1: The extension sends `off`

**Files:**
- Modify: `tools/chrome-odoo/worker.js` (`summary()` and a new `timeOff()`)
- Test: `tools/test_buddy_link.py` (class `Locked`, or a new class `TimeOff`)
- Docs: `docs/HANDOVER.md` §3.5 (the summary's keys)

**Interfaces:**
- Produces: the Odoo summary key `off: [[kind, from, to], ...]`, kind `"v"`/`"l"`, from/to epoch seconds (UTC), ordered by `from`.

- [ ] **Step 1: Write the test**

```python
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
```

- [ ] **Step 2: Run it**

Run: `cd ~/Monitor-Buddy && python3 -m unittest tools.test_buddy_link -k TimeOff`
Expected: PASS already (`odoo()` forwards unknown keys); it pins that behaviour. If it fails, keep `off` out of the trimming loop in `odoo()`.

- [ ] **Step 3: Add `timeOff(uid, now)` to `worker.js`**

Find the employee with `hr.employee` `search_read` `[['user_id','=',uid]]`, limit 1. Read `hr.leave` with domain `[['employee_id','=',id], ['state','=','validate'], ['date_to','>=',utc(now)], ['date_from','<=',utc(now + 30 days)]]`, order `date_from asc`, limit 6, fields `work_entry_type_id`, `date_from`, `date_to`; on error retry once with `holiday_status_id` in place of `work_entry_type_id`. Map each to `[/annual|vacation|holiday/i.test(typeName) ? 'v' : 'l', seconds(date_from), seconds(date_to)]`. In `summary()`, run it in the same `Promise.all` wrapped as `timeOff(uid, now).catch(() => undefined)`, and add `off` to the returned object only when it is an array.

- [ ] **Step 4: Check against the live Odoo**

In Chrome on `chrome://extensions`, reload "Monitor Buddy" (user click if the debugger cannot reach that page). After a minute:
Run: `python3 -c "import json,os;d=json.load(open(os.path.expanduser('~/.cache/monitor-buddy/odoo.json')));print(d.get('off'), d.get('error'))"`
Expected: a list (empty is right when no approved time off lies in the next 30 days), error `None`.

- [ ] **Step 5: HANDOVER §3.5**

One line for `off` with the rule for its kind, where the other keys of the summary are listed.

---

### Task 2: The firmware keeps the list and shows the sign

**Files:**
- Modify: `lib/persona/persona.h`, `lib/persona/persona.cpp` (`personaBackText`)
- Modify: `src/main.cpp`: `odooFromPc()` (~2138), `setup()` (next to `dayLoad()`), `updateBuddyMood()` (the branch before `pc.known && pc.locked`, ~6100, and `faceHold`, ~6143)
- Test: `test/test_persona/test_main.cpp`, `tools/sim/tests/test_statuses.py`, goldens `face_work_from_home`, `face_on_vacation`, `face_on_leave`
- Docs: `docs/HANDOVER.md` (LittleFS files table: `/off.json`; §7.4 status table: 26 to 28), `README.md` (one line where the face statuses are listed)

**Interfaces:**
- Consumes: the `off` key of Task 1.
- Produces: `void personaBackText(time_t end, uint8_t weekend, uint8_t workEnd, char *out, size_t size);` writes `BACK MONDAY 1 DEC` in the local time zone (`localtime_r`).

- [ ] **Step 1: Write the native tests** (TZ set with `setenv("TZ", "<+04>-4", 1); tzset();` in the test)

```cpp
static void test_back_is_the_next_work_day() {
  char text[PERSONA_CAPTION];
  personaBackText(local(2026, 12, 1, 18, 0), WEEKEND_SAT_SUN, 17, text, sizeof(text));   // Tuesday after work
  TEST_ASSERT_EQUAL_STRING("BACK WEDNESDAY 2 DEC", text);
  personaBackText(local(2026, 12, 4, 18, 0), WEEKEND_SAT_SUN, 17, text, sizeof(text));   // Friday
  TEST_ASSERT_EQUAL_STRING("BACK MONDAY 7 DEC", text);
  personaBackText(local(2026, 12, 1, 13, 0), WEEKEND_SAT_SUN, 17, text, sizeof(text));   // a half day
  TEST_ASSERT_EQUAL_STRING("BACK TUESDAY 1 DEC", text);
}
```

`local(y, m, d, h, min)` is a test helper around `mktime`.

- [ ] **Step 2: Run, see it fail**

Run: `cd ~/Monitor-Buddy && pio test -e native -f test_persona`
Expected: FAIL, `personaBackText` not declared.

- [ ] **Step 3: Implement `personaBackText`**

Local date of `end`; when that day is a work day and its hour is under `workEnd`, it is the day; otherwise step a day at a time (at most 14) to the next work day.

- [ ] **Step 4: Run, see it pass**

Run: `pio test -e native -f test_persona`
Expected: all PASS.

- [ ] **Step 5: Write the simulator tests** in `tools/sim/tests/test_statuses.py`, booting with `make_buddy(when=MONDAY_8AM.replace(hour=9, minute=0))`, `b.run(12)`, then `b.state(**pc_state())` and `b.odoo(**odoo_data(b, dev=False, off=...))`:
  - `test_work_from_home_when_the_laptop_stays_away`: `off=[]`; no laptop; after `b.run(28 * 60)` status is not 26; after `b.run(3 * 60)` `status(b, mark) == '26 WORK FROM HOME'`, `b.page() == 0`; golden `face_work_from_home`; `b.state(**pc_state())`, `b.run(2)`: status starts with `'0'`.
  - `test_on_vacation_with_the_day_back`: `off=[['v', now - 3600, <Wednesday 7 Jan 18:00 local>]]`; laptop gone 31 min: `'27 ON VACATION'`; golden `face_on_vacation` (shows `BACK THURSDAY 8 JAN`).
  - `test_on_leave_while_the_laptop_is_locked`: `off=[['l', now - 60, now + 8 * 3600]]`; `b.state(**pc_state(locked=True))`, `b.run(2)`: `'28 ON LEAVE'`; golden `face_on_leave`.
  - `test_locked_without_time_off_is_still_away`: `off=[]`, locked at 10:00: `'3 AWAY'`.
  - `test_time_off_survives_a_restart_and_an_odoo_packet_without_it`: send a vacation list; `b.read_json('/off.json')` equals it; `b.odoo(**odoo_data(b, dev=False))` (no `off`); `b.power_cycle()`, `b.run(12)`; laptop gone 31 min: `'27 ON VACATION'`; then `off=[]` empties: laptop gone: `'26 WORK FROM HOME'`.
  - `test_no_sign_without_a_list_or_outside_work_hours`: a Buddy never sent `off`, laptop gone 31 min at 10:00: no status 26 in the log; with `off=[]`: none after `run_until('17:01')`, and none on a Saturday boot (`MONDAY_8AM + timedelta(days=5)`, 10:00).

- [ ] **Step 6: Run, see them fail**

Run: `cd ~/Monitor-Buddy/tools/sim && make && timeout 900 python3 -m pytest -q -p no:cacheprovider tests/test_statuses.py -k "home or vacation or leave or time_off or no_sign or still_away"`
Expected: FAIL on the missing statuses (`make` rebuilds the native firmware; check `tools/sim/Makefile` for the target name).

- [ ] **Step 7: Implement in `src/main.cpp`**

- `struct OffEntry { char kind; int64_t from, to; };`, `static OffEntry offList[6]; static uint8_t offCount; static bool offKnown;`, `static const char *const OFF_PATH = "/off.json";`
- `static void offRead(JsonArrayConst list)` fills `offList` (kind other than `'v'` counts as `'l'`; skips `to <= from`) and sets `offKnown`.
- In `odooFromPc()`: when `body["off"].is<JsonArrayConst>()`, read it and, when it differs from what is in RAM, `writeJsonAtomic(OFF_PATH, doc)` with the array.
- `static void offLoad()` reads `OFF_PATH` in `setup()` next to `dayLoad()`.
- In `updateBuddyMood()`, before the `pc.known && pc.locked` branch: compute work hours and laptop gone (Global Constraints); the entry with `from <= utc < to` when `offKnown` and (gone or known and locked) gives 27/28 with `personaBackText(entry.to, settings.weekend, settings.work.end, …)` as `small`; else `offKnown` and gone in work hours gives 26. Add 26, 27, 28 to `faceHold`.

- [ ] **Step 8: Run the new tests, look at the three pictures, then write the goldens**

Run: `MBSIM_UPDATE_GOLDEN=1 timeout 900 python3 -m pytest -q -p no:cacheprovider tests/test_statuses.py -k "home or vacation or leave"` once the pictures in `tools/sim/out/` read right (caption and BACK line inside the screen), then the same without the variable.
Expected: PASS.

- [ ] **Step 9: Docs** as listed under Files.

---

### Task 3: Whole suites and install

- [ ] **Step 1:** `cd ~/Monitor-Buddy && python3 -m unittest discover -s tools` — expected: all pass (178).
- [ ] **Step 2:** `pio test -e native` — expected: all pass.
- [ ] **Step 3:** `cd tools/sim && timeout 1500 python3 -m pytest -q -p no:cacheprovider tests` — expected: all pass; no existing golden changes.
- [ ] **Step 4:** `cd ~/Monitor-Buddy && pio run -e esp32-c6` — expected: SUCCESS.
- [ ] **Step 5:** `python3 tools/buddy_flash.py`, then `systemctl --user restart buddy-link.service` — expected: "The Buddy runs the new firmware."; health `slot` flips.
- [ ] **Step 6:** Live: `~/.cache/monitor-buddy/odoo.json` holds `off`, and `journalctl --user -u buddy-link.service -n 20` shows the O packet sent with no error. Update the test count in `docs/HANDOVER.md` (177 to 178).
- [ ] **Step 7:** `buddy-say "DONE: out of office installed"`.
