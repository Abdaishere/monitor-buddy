# Out-of-office faces Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A face per out-of-office sign: vacation, sick leave, birthday leave, other leave, work from home.

**Architecture:** Two new time-off kinds (`s`, `b`) from the Chrome extension, two new statuses (29, 30) in `updateBuddyMood()`, three new status moods drawn in `drawFace()` / `drawEyeShape()` / `faceStep()` next to MOOD_PARTY.

**Tech Stack:** Arduino C++ (ESP32-C6), Python simulator tests (`tools/sim`), Chrome MV3 worker.

**Spec:** `docs/superpowers/specs/2026-11-30-out-of-office-faces-design.md`

## Global Constraints

- Link protocol: `off` entries stay `[kind, from, to]`; kinds `v`, `s`, `b`, `l`; unknown kinds read as `l`.
- Captions: `ON VACATION`, `SICK LEAVE`, `BIRTHDAY LEAVE`, `ON LEAVE`, `WORK FROM HOME`; the BACK line under every time-off caption.
- Statuses: 26 WORK FROM HOME, 27 ON VACATION, 28 ON LEAVE, 29 SICK LEAVE, 30 BIRTHDAY LEAVE.
- Moods: `MOOD_VACATION 18`, `MOOD_SICK 19`, `MOOD_HOME 20`; birthday uses `MOOD_PARTY`; other leave `MOOD_AWAY`.
- No personal data in shipped files.

## Review Focus

- Cat, robot and minimal face styles: the hat, ice pack and house must not hide the eyes or leave the screen.
- A blink or the caption alternation must not break the new faces mid-frame.
- An `/off.json` written by the previous build (`v`/`l` only) still loads.

---

### Task 1: Kinds `s` and `b`, statuses 29 and 30

**Files:** Modify `tools/chrome-odoo/worker.js` (`timeOff`), `src/main.cpp` (`OffEntry`, `offRead`, `offSave`, `updateBuddyMood`); Test `tools/sim/tests/test_statuses.py`

- [ ] **Step 1: Write the failing tests** `test_sick_leave_with_the_day_back` (`['s', now - 60, now + 8 * 3600]`, locked → `29 SICK LEAVE`, golden `face_sick_leave`), `test_birthday_leave_is_a_party` (`['b', ...]` → `30 BIRTHDAY LEAVE`, golden `face_birthday_leave`), and in `test_time_off_survives_...` an `s` and a `b` entry kept by `/off.json`.
- [ ] **Step 2: Run** `cd tools/sim && python3 -m pytest -q tests/test_statuses.py -k "sick or birthday or survives"` — Expected: FAIL (`28 ON LEAVE`; `/off.json` holds `l`).
- [ ] **Step 3: Implement** kinds in `offRead`/`offSave`, statuses 29/30 with `MOOD_SICK`/`MOOD_PARTY` (`MOOD_SICK` defined, drawn as normal until Task 2), worker regexes `/sick/i` → `s`, `/birthday/i` → `b` before the vacation one.
- [ ] **Step 4: Run** the same command — Expected: PASS.

### Task 2: The faces

**Files:** Modify `src/main.cpp` (`faceStep`, `drawEyeShape`, `drawEyelidMask`, `drawFace`, new `drawSunHat`, `drawSickProps`, `drawHome`); goldens `tools/sim/golden/face_{on_vacation,work_from_home,sick_leave}.png`

- [ ] **Step 1: Run** `python3 -m pytest -q tests/test_statuses.py -k "vacation or work_from_home or sick"` after the moods switch (27 → `MOOD_VACATION`, 26 → `MOOD_HOME`) — Expected: FAIL on the golden pictures.
- [ ] **Step 2: Draw** the faces per the spec table; look at each picture in all four face styles (`settings.face`), then regenerate the goldens with `MBSIM_UPDATE_GOLDEN=1`.
- [ ] **Step 3: Run** the full suites: `python3 -m unittest discover -s tools`, `pio test -e native`, simulator, `pio run -e esp32-c6` — Expected: all pass.

### Task 3: Docs and install

- [ ] `docs/HANDOVER.md` §3.5 `off` kinds, §7.4 rows 9 and 10; README line.
- [ ] Install over Wi-Fi (`tools/buddy_flash.py`), restart `buddy-link.service`, check the build id, screenshot each face off the real screen with test entries, then clear them.
