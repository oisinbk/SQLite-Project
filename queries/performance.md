# Query plans: indexes and views

I ran `EXPLAIN QUERY PLAN` on every SQL statement the app runs (the four files in this folder
and the data browser's queries) to see how SQLite executes them, then added indexes only
where the plan showed avoidable work.

Data size: 1,000 participants, 12,275 daily logs, 59,475 physical RT trials, 35,688 cognitive
RT trials. SQLite 3.49.1. Times are medians of repeated runs on a laptop, so only the
relative difference matters.

## Reading a plan

| Plan line | Meaning |
|---|---|
| `SCAN t` | reads every row of table `t` |
| `SEARCH t USING INDEX i (col=?)` | jumps straight to the matching rows through index `i` |
| `USING INDEX i` | walks the index in order, but looks up each row in the table for the other columns |
| `USING COVERING INDEX i` | the index alone has every column needed: no table lookups |
| `USE TEMP B-TREE FOR GROUP BY / ORDER BY` | sorts the rows first |
| `AUTOMATIC INDEX` | SQLite builds a temporary index for this one query run |

## Finding 1: the primary keys already do most of the work

Every table has a composite primary key such as `(participant_id, day)`, and SQLite keeps an
index for each one (`sqlite_autoindex_...`). Those indexes already serve the queries:

- `missing_data_report`: `SEARCH daily_logs USING COVERING INDEX sqlite_autoindex_daily_logs_1 (participant_id=? AND day=?)`.
  The lookup of each expected morning already goes straight to the row.
- `PARTITION BY participant_id` and `GROUP BY participant_id, day` walk the primary key index,
  which is already in that order, so no extra sort.
- `late_sleepers_sleep_quality` needs every answered night, so `SCAN daily_logs` is the right plan.
  An index can't help a query that reads (almost) the whole table.
- The joins between CTEs use `AUTOMATIC ... INDEX`: SQLite indexes the intermediate result by
  itself. A CTE is not a stored table, so I couldn't add an index there anyway.

## Finding 2: one covering index removes 59,475 table lookups

Both reaction-time analyses average the valid presses per morning
(the `reaction_time_per_morning` view). Before:

```
SCAN physical_rt USING INDEX sqlite_autoindex_physical_rt_1
```

The primary key index gives the `GROUP BY participant_id, day` order, but `rt_ms` is not in it,
so SQLite looks up every one of the 59,475 trial rows in the table. Added in `schema.sql`:

```sql
CREATE INDEX physical_rt_by_morning ON physical_rt (participant_id, day, rt_ms);
```

After:

```
SCAN physical_rt USING COVERING INDEX physical_rt_by_morning
```

| Statement | Without the index | With the index |
|---|---|---|
| `reaction_time_per_morning` (the view alone) | 11.2 ms | 9.1 ms |
| `within_person_sleep_vs_reaction_time` | 31.1 ms | 28.1 ms |
| `rolling_sleep_debt_vs_reaction_time` | 47.0 ms | 43.9 ms |

The cost: about 0.9 MB more on disk and slightly slower inserts. A small win at this size, but
it grows with the number of trials, and it is the only plan where an index removed real work.

## Indexes I tried and did not keep

| Index | Result |
|---|---|
| `daily_logs (day)`, for the browser's day filter | **Slower**: 0.8 ms -> 2.5 ms. SQLite switched to `SEARCH ... (day>? AND day<?)` plus `USE TEMP B-TREE FOR ORDER BY`, so it had to sort half the table instead of walking the primary key in `ORDER BY` order and stopping at `LIMIT 1000`. |
| `daily_logs (participant_id, day, fell_asleep, woke_up)`, covering for the sleep hours | No measurable gain (12.9 ms -> 12.6 ms), and it copies most of the table. |

## Known trade-off: the browser's optional filter

The data browser filters with `WHERE (? IS NULL OR participant_id = ?)`, so one query works with
and without a participant. SQLite plans the query before it sees the values, so it can't use the
primary key for one participant:

```
SCAN physical_rt USING INDEX sqlite_autoindex_physical_rt_1                                        -- 1.4 ms
SEARCH physical_rt USING INDEX sqlite_autoindex_physical_rt_1 (participant_id=? AND day>? AND day<?) -- 0.02 ms, with WHERE participant_id = ?
```

At 1.4 ms this doesn't matter, so I kept the simpler single query. With much more data I would
add `participant_id = ?` to the WHERE clause only when a participant is chosen.

## Views

`schema.sql` defines two views, so logic that was repeated in several queries is written once:

- `sleep_per_night`: each daily log plus `sleep_hours`. The `julianday` calculation used to be
  repeated in the browser and in three analysis queries.
- `reaction_time_per_morning`: the average valid press (>= 120 ms) per morning. It used to be
  an identical CTE in both reaction-time analyses.

Views are for readability, not speed: SQLite merges a simple view into the query that uses it,
so the browser's daily logs query has the same plan through the view as before
(`SCAN daily_logs USING INDEX sqlite_autoindex_daily_logs_1`). Every query result is identical
before and after.

## Try it

In DB Browser for SQLite (Execute SQL tab), put `EXPLAIN QUERY PLAN` in front of any query.
