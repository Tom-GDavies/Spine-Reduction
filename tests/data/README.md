# Test data

## tiny.goal

A hand-written GOAL trace with 2 ranks, small enough to work out by hand. Use it to
check `parse_goal`, `compute_send_times` and the simulator before running them on
the full ATLAHS traces.

Times are in nanoseconds; sizes are in bytes.

### What it covers

| Case | Where |
|---|---|
| Same labels (`l1`, `l2`, ...) used on both ranks | everywhere: labels are only unique within a rank |
| An operation with two requirements: starts at the **later** of the two | rank 0 `l5` (requires `l4` and `l6`) |
| A `requires` line that appears **before** the operation it mentions is defined | rank 0 `l5 requires l6` comes before `l6:` |
| A `recv` that has to **wait** for its send | rank 1 `l2` (ready at 500, send at 1000) |
| A `recv` whose send happened **earlier**: finishes when its own requirements are done | rank 0 `l7` (ready at 1000, send at 500) |
| A chain across both ranks: send → recv → calc → send → recv | rank 0 `l2` → rank 1 `l2`, `l3`, `l4` → rank 0 `l3`, `l4`, `l5` → rank 1 `l6` |
| Two sends between the same ranks, matched by tag | rank 1 `l4` (tag 2) and `l5` (tag 4) |
| Tags with leading zeros: keep them as strings | all tags |

### Working

Rules: an operation starts when everything it requires has finished (time 0 if it
requires nothing). `calc` finishes `duration` after it starts; `send` finishes when it
starts; `recv` finishes at the later of its start and its matching send's start.

| Rank | Op | Kind | Requires | Start | Finish |
|---|---|---|---|---|---|
| 0 | l1 | calc 1000 | – | 0 | 1000 |
| 1 | l1 | calc 500 | – | 0 | 500 |
| 1 | l5 | send tag 4 | r1 l1 (500) | **500** | 500 |
| 0 | l2 | send tag 1 | r0 l1 (1000) | **1000** | 1000 |
| 0 | l6 | calc 50 | r0 l1 (1000) | 1000 | 1050 |
| 0 | l7 | recv tag 4 | r0 l1 (1000); send at 500 | 1000 | 1000 |
| 1 | l2 | recv tag 1 | r1 l1 (500); send at 1000 | 500 | 1000 |
| 1 | l3 | calc 2000 | r1 l2 (1000) | 1000 | 3000 |
| 1 | l4 | send tag 2 | r1 l3 (3000) | **3000** | 3000 |
| 0 | l3 | recv tag 2 | r0 l1 (1000); send at 3000 | 1000 | 3000 |
| 0 | l4 | calc 300 | r0 l3 (3000) | 3000 | 3300 |
| 0 | l5 | send tag 3 | r0 l4 (3300), r0 l6 (1050) | **3300** | 3300 |
| 1 | l6 | recv tag 3 | r1 l4 (3000); send at 3300 | 3000 | 3300 |

### Expected results

`compute_send_times` (in nanoseconds, before multiplying by `time_unit_s`):

| Send | Start (ns) |
|---|---|
| rank 1 `l5` | 500 |
| rank 0 `l2` | 1000 |
| rank 1 `l4` | 3000 |
| rank 0 `l5` | 3300 |

Ideal-network job time (the last operation to finish): **3300 ns**.

In the simulator, transfers take time, so every send and the job finish later than
this. If both ranks are put on the same rack, nothing uses the network, and the
simulator's job time should equal this ideal 3300 ns.
