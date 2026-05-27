"""Event store for loading and managing domain events."""
import json
import os


class EventStore:
    """Loads domain events from stream files and provides replay access.

    Events are loaded from JSON files in the data directory, filtered
    by active stream configuration, and prepared for sequential replay.
    """

    def __init__(self, config, data_dir=None):
        self.config = config
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(__file__), "data")
        self.data_dir = data_dir
        self._events = []

    def load_streams(self):
        """Load events from all active stream files."""
        stream_files = sorted([
            f for f in os.listdir(self.data_dir)
            if f.startswith("stream_") and f.endswith(".json")
        ])

        for filename in stream_files:
            filepath = os.path.join(self.data_dir, filename)
            with open(filepath, "r") as f:
                records = json.load(f)

            for record in records:
                if self.config.is_stream_active(record["stream_id"]):
                    self._events.append(record)

        return self._events

    def get_ordered_events(self):
        """Return events in replay order.

        Events are sorted by timestamp and sequence number for
        deterministic replay. Note: seq is local to each stream
        and does not provide global ordering across streams.
        """
        return sorted(
            self._events,
            key=lambda e: (e["timestamp"], e["seq"])
        )

    def get_event_count(self):
        """Return total number of loaded events."""
        return len(self._events)

    def get_streams_loaded(self):
        """Return set of stream IDs that contributed events."""
        return list(set(e["stream_id"] for e in self._events))
