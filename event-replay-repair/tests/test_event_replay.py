"""Tests for the event replay engine output validation."""
import json
import os
import pytest


OUTPUT_DIR = "/app/runtime/output"


def load_json(filename):
    """Load a JSON output file."""
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "r") as f:
        return json.load(f)


# ============================================================
# EASY TESTS (4) - pass even with buggy code
# ============================================================

class TestOutputFileExistence:
    """Verify that the engine produces expected output files."""

    def test_replay_summary_file_exists(self):
        """The engine must produce a replay_summary.json output file."""
        path = os.path.join(OUTPUT_DIR, "replay_summary.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )

    def test_projections_file_exists(self):
        """The engine must produce a projections.json output file."""
        path = os.path.join(OUTPUT_DIR, "projections.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )

    def test_window_aggregates_file_exists(self):
        """The engine must produce a window_aggregates.json output file."""
        path = os.path.join(OUTPUT_DIR, "window_aggregates.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )

    def test_event_order_file_exists(self):
        """The engine must produce an event_order.json output file."""
        path = os.path.join(OUTPUT_DIR, "event_order.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )


# ============================================================
# MEDIUM TESTS (4) - require 1-2 bug fixes each
# ============================================================

class TestStreamIngestion:
    """Verify correct stream filtering during event loading."""

    def test_all_streams_loaded(self):
        """All three streams (orders, payments, inventory) must be loaded.
        The engine should include events from all active streams listed
        in the configuration.

        Bug hint: check how active_streams list is parsed in
        /app/runtime/config_loader.py - whitespace handling matters."""
        data = load_json("replay_summary.json")
        streams = set(data["streams_loaded"])
        assert "inventory" in streams, (
            "Stream 'inventory' was not loaded. "
            "Check stream filtering in /app/runtime/config_loader.py - "
            "verify the comma-separated list parsing strips whitespace."
        )
        assert len(streams) == 3, (
            f"Expected 3 streams loaded, got {len(streams)}: {streams}"
        )

    def test_total_event_count(self):
        """Total event count must include records from all 3 stream files.
        orders=20, payments=17, inventory=18 -> total=55."""
        data = load_json("replay_summary.json")
        assert data["total_events_replayed"] == 55, (
            f"Expected 55 total events (20+17+18), got {data['total_events_replayed']}. "
            "Some stream data may be filtered incorrectly."
        )


class TestSnapshotInterval:
    """Verify projection engine uses correct windowed snapshot interval."""

    def test_snapshot_interval_from_windowed_section(self):
        """The snapshot_interval in output must be 10
        (from [projection.windowed] section), not 50 (from [projection] section).

        The windowed configuration section provides the authoritative
        interval for window-based snapshot capture."""
        data = load_json("replay_summary.json")
        assert data["snapshot_interval"] == 10, (
            f"Expected snapshot_interval=10 (from [projection.windowed]), "
            f"got {data['snapshot_interval']}. "
            "Check which config section is read in /app/runtime/config_loader.py."
        )

    def test_window_snapshot_count(self):
        """With 55 events and snapshot_interval=10, there should be 5
        window snapshots captured (at events 10, 20, 30, 40, 50)."""
        data = load_json("replay_summary.json")
        assert data["window_snapshots_captured"] == 5, (
            f"Expected 5 window snapshots (55 events / interval 10), "
            f"got {data['window_snapshots_captured']}. "
            "This requires both correct snapshot_interval (10 from "
            "[projection.windowed]) and all streams loaded (55 events)."
        )


# ============================================================
# HARD TESTS (3) - require 3-4 bug fixes together
# ============================================================

class TestWindowAggregates:
    """Verify window aggregate computation is correct."""

    def test_window_aggregates_use_final_values(self):
        """Window aggregates must reflect the final snapshot state for
        each aggregate, not cumulative sums across snapshots.

        If an aggregate appears in multiple window snapshots, its
        total_amount should equal the value from the LAST snapshot
        it appeared in, not the sum of all snapshot values.

        Uses last-write-wins semantics for aggregate state."""
        data = load_json("window_aggregates.json")
        for agg in data["window_aggregates"]:
            # With last-write-wins, event_count should match the actual
            # number of events processed for that aggregate at last snapshot
            # It should NOT be multiplied by snapshot_appearances
            if agg["snapshot_appearances"] > 1:
                # If accumulated incorrectly, event_count would be
                # actual_count * snapshot_appearances
                assert agg["event_count"] <= 20, (
                    f"Aggregate {agg['aggregate_id']}: event_count={agg['event_count']} "
                    f"is unreasonably high (appeared in {agg['snapshot_appearances']} "
                    f"snapshots). Check /app/runtime/projection_engine.py "
                    f"compute_window_aggregates - values should use last-write-wins, "
                    f"not cumulative addition across snapshots."
                )

    def test_window_aggregate_amounts_valid(self):
        """Window aggregate total_amount values must be within reasonable
        bounds. No single aggregate in the source data exceeds 2000.00
        initial amount, so final amounts after updates should remain bounded.

        Accumulation bugs would produce amounts that grow with each
        snapshot appearance, easily exceeding valid business ranges."""
        data = load_json("window_aggregates.json")
        for agg in data["window_aggregates"]:
            assert -5000.0 <= agg["total_amount"] <= 5000.0, (
                f"Aggregate {agg['aggregate_id']}: total_amount={agg['total_amount']} "
                f"exceeds valid range [-5000, 5000]. "
                f"This suggests values are being summed across "
                f"{agg['snapshot_appearances']} window snapshots instead of "
                f"using final snapshot values. Check accumulation logic in "
                f"/app/runtime/projection_engine.py compute_window_aggregates."
            )


class TestEventOrdering:
    """Verify deterministic ordering of replayed events."""

    def test_event_replay_deterministic_ordering(self):
        """Events must be sorted by (timestamp, stream_id, seq) for
        deterministic replay order.

        When two events share the same timestamp, stream_id must break
        the tie before seq number. Check sort key in
        /app/runtime/event_store.py get_ordered_events method."""
        data = load_json("event_order.json")
        events = data["events"]

        if len(events) < 2:
            return

        for i in range(len(events) - 1):
            curr = events[i]
            nxt = events[i + 1]
            curr_key = (curr["timestamp"], curr["stream_id"], curr["seq"])
            nxt_key = (nxt["timestamp"], nxt["stream_id"], nxt["seq"])
            assert curr_key <= nxt_key, (
                f"Events not in deterministic order at position {i}. "
                f"Got ({curr['timestamp']}, {curr['stream_id']}, {curr['seq']}) "
                f"before ({nxt['timestamp']}, {nxt['stream_id']}, {nxt['seq']}). "
                f"Sort key must include stream_id for tiebreaking - "
                f"check /app/runtime/event_store.py get_ordered_events sort."
            )
