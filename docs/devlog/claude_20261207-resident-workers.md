# Resident workers (0.11.0)

Automated jobs spawned a fresh claude per job. A resident is one long-lived claude
per job type: `workers.submit()` types each job into it while idle, overflows to a
one-off worker while busy (never queues, never drops), and replaces it on the first
job after the daily restart boundary. Routines opt in with `resident: true`.
Residents compact past 200k tokens through Claude Code's own
`CLAUDE_CODE_AUTO_COMPACT_WINDOW` env var (present in 2.1.337, which also names the
`autoCompactWindow` setting as its equivalent). Tests: `tests/resident_test.py`,
`tests/routines_test.py`.
