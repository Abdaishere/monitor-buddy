# A face for each out-of-office sign

Builds on `2026-11-26-out-of-office-design.md`: each sign gets its own face, so the room reads the reason at a glance.

## Faces

| Odoo type name | Kind | Status | Caption | Face |
|---|---|---|---|---|
| annual, vacation or holiday | `v` | 27 | ON VACATION | happy eyes and blush under a straw sun hat with a red band, a small sun turning in the top left corner |
| sick | `s` | 29 | SICK LEAVE | pale green eyes with drooping lids looking down, a slow shiver, an ice pack on the head, a thermometer in the mouth |
| birthday | `b` | 30 | BIRTHDAY LEAVE | the party face: hat and confetti |
| any other | `l` | 28 | ON LEAVE | the sleeping face, as before |
| work day without the laptop | | 26 | WORK FROM HOME | calm eyes glancing at a small house in the top right corner, smoke rising from its chimney |

The BACK line stays under every time-off caption. The faces are drawn from shapes, as the party hat is, so they move and fit every face style; bitmap pictures, as the lunch face uses, would need new art for each one.

## Data

`tools/chrome-odoo/worker.js` picks the kind from the type's name, sick and birthday before vacation. The firmware keeps `v`, `s` and `b` in `/off.json` and reads any other kind as `l`, so firmware from before this change shows ON LEAVE for the new kinds.

## Tests

Simulator: SICK LEAVE and BIRTHDAY LEAVE with their BACK line; `/off.json` keeps `s` and `b`; golden pictures for the five faces.
