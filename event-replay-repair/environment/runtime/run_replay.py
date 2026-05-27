"""Main entry point for the event replay engine.

Loads domain events from stream files, replays them in order to build
materialized projections, computes window aggregates, and writes results
to output files.
"""
import json
import os
import sys

from runtime.config_loader import ReplayConfig
from runtime.event_store import EventStore
from runtime.projection_engine import ProjectionEngine


def main():
    """Run the event replay engine."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(base_dir, "output")

    os.makedirs(output_dir, exist_ok=True)

    # Load configuration
    config = ReplayConfig()

    # Load events from stream files
    store = EventStore(config)
    store.load_streams()

    # Get events in replay order
    ordered_events = store.get_ordered_events()

    # Build projections by replaying events
    engine = ProjectionEngine(config)
    projections = engine.replay_events(ordered_events)

    # Compute window aggregates from snapshots
    window_aggregates = engine.compute_window_aggregates()

    # Write replay summary
    replay_summary = {
        "total_events_replayed": store.get_event_count(),
        "streams_loaded": store.get_streams_loaded(),
        "active_streams": list(config.active_streams),
        "snapshot_interval": config.snapshot_interval,
        "projections_built": len(projections),
        "window_snapshots_captured": len(engine.window_snapshots)
    }

    with open(os.path.join(output_dir, "replay_summary.json"), "w") as f:
        json.dump(replay_summary, f, indent=2)

    # Write projection state
    projection_output = {
        "projection_count": len(projections),
        "projections": list(projections.values())
    }

    with open(os.path.join(output_dir, "projections.json"), "w") as f:
        json.dump(projection_output, f, indent=2)

    # Write window aggregates
    aggregate_output = {
        "aggregate_count": len(window_aggregates),
        "snapshot_interval": config.snapshot_interval,
        "window_aggregates": window_aggregates
    }

    with open(os.path.join(output_dir, "window_aggregates.json"), "w") as f:
        json.dump(aggregate_output, f, indent=2)

    # Write event ordering log (for verification)
    ordering_log = []
    for i, event in enumerate(ordered_events):
        ordering_log.append({
            "position": i,
            "event_id": event["event_id"],
            "stream_id": event["stream_id"],
            "timestamp": event["timestamp"],
            "seq": event["seq"]
        })

    with open(os.path.join(output_dir, "event_order.json"), "w") as f:
        json.dump({"event_count": len(ordering_log), "events": ordering_log}, f, indent=2)


if __name__ == "__main__":
    main()
