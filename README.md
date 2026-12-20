# queued-job-stall-classifier

Classifies a cloud job still queued **before** any resource is allocated -- so no worker has started and there is no heartbeat to watch -- as normal queueing, platform congestion, a platform incident, or a likely-stalled queue entry, and recommends keep waiting, probing, cancelling and requeueing, or switching lanes. Shell only: it polls nothing and evaluates the observations you supply.

## Where the idea comes from

A GPU generation job sat in a free-tier queue for a very long time without ever being allocated a device. Because no worker had started, there was no heartbeat, no log, and no execution signal to distinguish "the platform is just busy" from "this queue entry will never move." The only useful signals were the elapsed wait compared with the typical wait, whether the queue position moved, and the platform's own status. This describes only the shape of that experience; it includes no real platform or account names.

## Design notes

Pure functions live in `src/core.py`; IO lives only in `src/cli.py`. The functions are `classify_queue`, `classify_batch`, and `summarize`.

An observation is `{"allocated": bool, "waited_minutes": float, "expected_wait_minutes": float, "position": int|null, "position_delta": int|null, "platform_status": "normal"|"congested"|"incident"|"unknown"}`, where `position_delta` is places moved in the last observation window (null = unknown). `wait_ratio` is waited over expected.

Verdicts, in priority order: `already_allocated` (out of scope -- a started job needs a heartbeat/stale watcher, a different segment of the lifecycle), `inconclusive` (missing or non-positive expected wait), `platform_incident`, `likely_stalled` (wait_ratio at or above `stall_ratio`, default 3.0, and position_delta exactly 0), `platform_congestion` (congested status and wait_ratio at or above `congestion_ratio`, default 1.0), `unknown_no_signal` (no position info at all and wait_ratio at or above 2.0), and otherwise `normal_queue`. A moving position is never called stalled. Batch verdicts: `has_stalled`, `needs_attention`, `all_normal`, `inconclusive` for an empty list.

## Usage

`queue.json` holds one observation object or a list of them. Invented example:

```json
[
  {"allocated": false, "waited_minutes": 180, "expected_wait_minutes": 30,
   "position": 17, "position_delta": 0, "platform_status": "normal"},
  {"allocated": false, "waited_minutes": 20, "expected_wait_minutes": 30,
   "position": 8, "position_delta": 4, "platform_status": "normal"}
]
```

```sh
python3 src/cli.py --input queue.json --json
python3 src/cli.py --input queue.json --stall-ratio 4.0
```

Exit codes: `0` normal_queue / already_allocated / all_normal, `1` platform_congestion / platform_incident / unknown_no_signal / needs_attention, `2` likely_stalled / has_stalled / inconclusive.

## Tests

```sh
python3 -m unittest discover -s test -v
```

## License

MIT.
