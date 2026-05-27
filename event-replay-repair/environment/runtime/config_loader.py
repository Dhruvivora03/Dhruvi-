"""Configuration loader for event replay engine."""
import configparser
import os


class ReplayConfig:
    """Loads and provides access to event replay configuration.

    Configuration is read from config.ini which contains settings for
    stream selection, projection building, and replay execution.
    """

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "config.ini")
        self._parser = configparser.ConfigParser()
        self._parser.read(config_path)
        self._load_settings()

    def _load_settings(self):
        # Stream settings
        raw_streams = self._parser.get("streams", "active_streams")
        self._active_streams = set(raw_streams.split(","))
        self.replay_mode = self._parser.get("streams", "replay_mode")
        self.validate_checksums = self._parser.getboolean("streams", "validate_checksums")

        # Projection settings - snapshot interval controls window boundaries
        self.snapshot_interval = self._parser.getint("projection", "snapshot_interval")
        self.output_format = self._parser.get("projection", "output_format")
        self.include_metadata = self._parser.getboolean("projection", "include_metadata")

        # Replay settings
        self.batch_size = self._parser.getint("replay", "batch_size")
        self.strict_ordering = self._parser.getboolean("replay", "strict_ordering")
        self.dedup_events = self._parser.getboolean("replay", "dedup_events")

    def is_stream_active(self, stream_name):
        """Check if a stream is in the active set."""
        return stream_name in self._active_streams

    @property
    def active_streams(self):
        return self._active_streams
