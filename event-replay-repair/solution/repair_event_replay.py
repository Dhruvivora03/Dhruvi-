#!/usr/bin/env python3
"""Repair script for event replay engine. Patches bugs and re-runs."""
import os
import sys


def patch_config_loader():
    """Fix Bug A: whitespace in comma-split active streams list.
    Fix Bug B: wrong config section for snapshot_interval."""
    path = "/app/runtime/config_loader.py"
    with open(path, "r") as f:
        content = f.read()

    # Bug A: strip whitespace from comma-separated active streams
    content = content.replace(
        'self._active_streams = set(raw_streams.split(","))',
        'self._active_streams = set(item.strip() for item in raw_streams.split(","))'
    )

    # Bug B: read snapshot_interval from [projection.windowed] not [projection]
    content = content.replace(
        'self.snapshot_interval = self._parser.getint("projection", "snapshot_interval")',
        'self.snapshot_interval = self._parser.getint("projection.windowed", "snapshot_interval")'
    )

    with open(path, "w") as f:
        f.write(content)


def patch_projection_engine():
    """Fix Bug C: window aggregate accumulation across snapshots.
    Should use assignment (last-write-wins) not addition."""
    path = "/app/runtime/projection_engine.py"
    with open(path, "r") as f:
        content = f.read()

    # Replace accumulating logic with assignment logic
    content = content.replace(
        '                # Accumulate values across window snapshots\n'
        '                window_totals[agg_id]["total_amount"] += state["total_amount"]\n'
        '                window_totals[agg_id]["event_count"] += state["event_count"]\n'
        '                window_totals[agg_id]["snapshot_appearances"] += 1',
        '                # Use final snapshot values (last-write-wins)\n'
        '                window_totals[agg_id]["total_amount"] = state["total_amount"]\n'
        '                window_totals[agg_id]["event_count"] = state["event_count"]\n'
        '                window_totals[agg_id]["snapshot_appearances"] += 1'
    )

    with open(path, "w") as f:
        f.write(content)


def patch_event_store():
    """Fix Bug D: add stream_id to sort key for deterministic ordering."""
    path = "/app/runtime/event_store.py"
    with open(path, "r") as f:
        content = f.read()

    # Add stream_id to sort key between timestamp and seq
    content = content.replace(
        'key=lambda e: (e["timestamp"], e["seq"])',
        'key=lambda e: (e["timestamp"], e["stream_id"], e["seq"])'
    )

    with open(path, "w") as f:
        f.write(content)


def main():
    patch_config_loader()
    patch_projection_engine()
    patch_event_store()

    # Re-run with fixed code
    sys.path.insert(0, "/app")
    for key in list(sys.modules.keys()):
        if key.startswith("runtime"):
            del sys.modules[key]

    from runtime.run_replay import main as run_main
    run_main()


if __name__ == "__main__":
    main()
