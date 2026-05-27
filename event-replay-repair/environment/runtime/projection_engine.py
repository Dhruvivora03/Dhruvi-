"""Projection engine that builds materialized views from events."""


class ProjectionEngine:
    """Builds materialized projections by replaying domain events.

    Processes ordered events through projection handlers to build
    aggregate state. Supports windowed snapshots for incremental
    state reconstruction.
    """

    def __init__(self, config):
        self.config = config
        self.projections = {}
        self.window_snapshots = []

    def replay_events(self, ordered_events):
        """Replay events to build projections.

        Events are processed in order, updating aggregate state.
        Window snapshots are captured at configured intervals.
        """
        for i, event in enumerate(ordered_events):
            self._apply_event(event)

            # Capture window snapshot at interval boundaries
            if (i + 1) % self.config.snapshot_interval == 0:
                snapshot = {}
                for agg_id, state in self.projections.items():
                    snapshot[agg_id] = dict(state)
                self.window_snapshots.append(snapshot)

        return self.projections

    def _apply_event(self, event):
        """Apply a single event to the projection state."""
        agg_id = event["aggregate_id"]
        event_type = event["event_type"]

        if agg_id not in self.projections:
            self.projections[agg_id] = {
                "aggregate_id": agg_id,
                "stream_id": event["stream_id"],
                "total_amount": 0.0,
                "event_count": 0,
                "last_updated": event["timestamp"],
                "status": "active"
            }

        state = self.projections[agg_id]
        state["event_count"] += 1
        state["last_updated"] = event["timestamp"]

        if event_type == "created":
            state["total_amount"] = event["payload"].get("amount", 0.0)
            state["status"] = "created"
        elif event_type == "updated":
            state["total_amount"] += event["payload"].get("delta", 0.0)
            state["status"] = "updated"
        elif event_type == "completed":
            state["status"] = "completed"
        elif event_type == "cancelled":
            state["status"] = "cancelled"
            state["total_amount"] = 0.0

    def compute_window_aggregates(self):
        """Compute aggregate statistics from window snapshots.

        For each aggregate, computes the final state across all
        captured window snapshots.
        """
        window_totals = {}

        for snapshot in self.window_snapshots:
            for agg_id, state in snapshot.items():
                if agg_id not in window_totals:
                    window_totals[agg_id] = {
                        "aggregate_id": agg_id,
                        "total_amount": 0.0,
                        "event_count": 0,
                        "snapshot_appearances": 0
                    }
                # Accumulate values across window snapshots
                window_totals[agg_id]["total_amount"] += state["total_amount"]
                window_totals[agg_id]["event_count"] += state["event_count"]
                window_totals[agg_id]["snapshot_appearances"] += 1

        return list(window_totals.values())
