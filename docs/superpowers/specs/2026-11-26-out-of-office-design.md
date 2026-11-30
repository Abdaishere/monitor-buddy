# Out of office on the Buddy

The Buddy stays on the office desk. When the laptop is elsewhere on a work day, the Buddy tells the room why the desk is empty.

## Rule

The laptop lives on the office desk and goes home only on work-from-home days, so on a sick day it is still there to read Odoo.

On a work day (`personaWorkDay()`), between `settings.work.start` and `settings.work.end`, with the clock set:

| Laptop | Odoo time off covering now | Caption | Small line |
|---|---|---|---|
| locked, or out of reach | a type named annual, vacation or holiday | ON VACATION | BACK THU 4 DEC |
| locked, or out of reach | any other type, sick leave included | ON LEAVE | BACK THU 4 DEC |
| not seen today, from 30 minutes after work starts | none | WORK FROM HOME | |
| locked | none | AWAY or LUNCH BREAK, as before | |

The rule is on once the Buddy holds a time-off list (`/off.json`, below), so a Buddy without the Chrome extension behaves as before. BACK names the day the time off ends when it ends on a work day before the afternoon (two hours after `settings.work.lunch`), as a half day does, else the next work day: Odoo ends a full day at its own calendar's end, which need not match `settings.work.end`. Time off uses `MOOD_AWAY`; WORK FROM HOME uses the calm awake face. All three count as away, so the pages do not slide. Unlocking the laptop, or its first packet after being out of reach, ends them.

## Data

- `tools/chrome-odoo/worker.js` reads the user's approved `hr.leave` records ending between now and 30 days ahead: the type (`work_entry_type_id`, or `holiday_status_id` on an Odoo that still has it), `date_from`, `date_to`. It adds `"off": [[kind, from, to], ...]` to its summary, at most 6, kind `"v"` or `"l"` by the rule above, times in epoch seconds. Type names stay on the laptop.
- `buddy_link.py` sends `off` inside the existing O message. `hide_names()` leaves it as it is: it holds no names.
- The firmware keeps `off` in LittleFS `/off.json`, written when it changes and read at boot. The 30-minute limit on Odoo data does not apply to it; entries that have ended are skipped. An O message without `off` leaves the file as it is; `"off": []` empties it.

## Approaches

1. **Picked.** The laptop sends the time off while it is on the office Wi-Fi; a work day without the laptop counts as working from home. Time off entered while the laptop is at home shows WORK FROM HOME.
2. Approach 1 plus a sealed note in a secret GitHub gist, which the Buddy polls every 5 minutes, so changes made at home arrive. Left for later.

## Tests

- Simulator: WORK FROM HOME after 30 minutes without the laptop in work hours (golden picture); ON VACATION with its BACK line; ON LEAVE with the laptop there and locked; the time off survives a restart; nothing before work start, after work end or on the weekend; the laptop coming back ends it.
- `tools/test_buddy_link.py`: `off` reaches the O message, also with names hidden.

## Docs

`docs/HANDOVER.md`: the O message's `off`, `/off.json`, the status table. README: one line.
