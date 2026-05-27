# Event Replay Engine — Debugging Task

## Overview

An event sourcing replay engine ingests domain events from multiple stream files, replays them in deterministic order to build materialized projections, computes windowed aggregate snapshots at configured intervals, and writes the reconstructed state to output files. The system processes three event streams representing different business domains.

## System Environment

- **Language**: Python 3.11
- **Runtime**: `/app/runtime/` (source, config, data, output)
- **Global system-wide tooling**: `uv` and `pytest` are available
- **No external dependencies**: uses Python standard library only

## Processing Stages

1. **Configuration Loading** — Reads `/app/runtime/config.ini` to determine active event streams, projection parameters (the `[projection.windowed]` section provides the authoritative snapshot interval for window-based capture), batch sizes, and replay settings.

2. **Event Ingestion** — Loads event records from `/app/runtime/data/stream_orders.json`, `/app/runtime/data/stream_payments.json`, and `/app/runtime/data/stream_inventory.json`. Each stream contains events for a specific business domain. Only events from streams in the configured active set are loaded.

3. **Event Ordering** — Sorts all loaded events into deterministic replay order using `(timestamp, stream_id, seq)` as the composite sort key. This ensures consistent projection state regardless of file load order.

4. **Projection Building** — Replays ordered events sequentially, applying each event to its aggregate's projection state. Window snapshots are captured at every `snapshot_interval` events (from `[projection.windowed]` section).

5. **Window Aggregation** — Computes aggregate statistics from captured window snapshots using last-write-wins semantics. When an aggregate appears in multiple snapshots, its final snapshot values are authoritative.

6. **Output Generation** — Writes `/app/runtime/output/replay_summary.json`, `/app/runtime/output/projections.json`, `/app/runtime/output/window_aggregates.json`, and `/app/runtime/output/event_order.json`.

## Problem

The engine executes without errors but produces incorrect output:
- Some stream data appears to be missing from the replay
- Window snapshots are captured at unexpected intervals
- Aggregate statistics in window output contain inflated values
- Event ordering shows non-deterministic behavior for concurrent events

## Expected Correct Output

When operating correctly:
- All 55 events from 3 streams (orders=20, payments=17, inventory=18) are replayed
- Snapshot interval is 10 events (windowed precision setting)
- 5 window snapshots are captured (at events 10, 20, 30, 40, 50)
- Window aggregates reflect final snapshot values (not cumulative sums)
- Events are deterministically ordered by (timestamp, stream_id, seq)

## Output Schema

### `/app/runtime/output/replay_summary.json`

| Field | Type | Description |
|-------|------|-------------|
| `total_events_replayed` | integer | Total number of events successfully loaded and replayed |
| `streams_loaded` | array[string] | List of stream identifiers that contributed events |
| `active_streams` | array[string] | Configured active stream names |
| `snapshot_interval` | integer | Configured interval for window snapshot capture |
| `projections_built` | integer | Number of unique aggregates with projection state |
| `window_snapshots_captured` | integer | Number of window snapshots taken during replay |

### `/app/runtime/output/projections.json`

| Field | Type | Description |
|-------|------|-------------|
| `projection_count` | integer | Number of projection entries |
| `projections` | array[object] | Projection state for each aggregate |
| `projections[].aggregate_id` | string | Unique aggregate identifier |
| `projections[].stream_id` | string | Source stream for this aggregate |
| `projections[].total_amount` | float | Current amount after all events applied |
| `projections[].event_count` | integer | Number of events applied to this aggregate |
| `projections[].last_updated` | string | Timestamp of last event applied |
| `projections[].status` | string | Current aggregate status |

### `/app/runtime/output/window_aggregates.json`

| Field | Type | Description |
|-------|------|-------------|
| `aggregate_count` | integer | Number of aggregate entries in window output |
| `snapshot_interval` | integer | Interval used for window capture |
| `window_aggregates` | array[object] | Per-aggregate window statistics |
| `window_aggregates[].aggregate_id` | string | Aggregate identifier |
| `window_aggregates[].total_amount` | float | Final amount from last snapshot appearance |
| `window_aggregates[].event_count` | integer | Event count from last snapshot appearance |
| `window_aggregates[].snapshot_appearances` | integer | Number of snapshots this aggregate appeared in |

### `/app/runtime/output/event_order.json`

| Field | Type | Description |
|-------|------|-------------|
| `event_count` | integer | Total events in ordering log |
| `events` | array[object] | Ordered event entries |
| `events[].position` | integer | Zero-based position in replay order |
| `events[].event_id` | string | Unique event identifier |
| `events[].stream_id` | string | Source stream identifier |
| `events[].timestamp` | string | Event timestamp (ISO 8601) |
| `events[].seq` | integer | Stream-local sequence number |

## Key Files

| File | Purpose |
|------|---------|
| `/app/runtime/run_replay.py` | Main entry point orchestrating the full replay process |
| `/app/runtime/config_loader.py` | Parses config.ini and exposes settings |
| `/app/runtime/config.ini` | Configuration with streams, projection, and replay sections |
| `/app/runtime/event_store.py` | Loads events from streams and provides ordered access |
| `/app/runtime/projection_engine.py` | Builds projections and computes window aggregates |
| `/app/runtime/data/stream_orders.json` | Order domain events (20 events) |
| `/app/runtime/data/stream_payments.json` | Payment domain events (17 events) |
| `/app/runtime/data/stream_inventory.json` | Inventory domain events (18 events) |

## Your Task

Identify and fix defects in the runtime source files under `/app/runtime/`. The data files are correct — only the Python source code and its interaction with the configuration contain bugs. Focus on:

- How configuration values are parsed and which sections are referenced
- How events are ordered for deterministic replay across streams
- How window aggregate statistics are computed from multiple snapshots
