"""Configuration loader for spatial index engine."""
import configparser
import os


class SpatialConfig:
    """Loads and provides access to spatial index configuration.

    Configuration is read from config.ini which contains settings for
    index construction, query execution, and data ingestion.
    """

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "config.ini")
        self._parser = configparser.ConfigParser()
        self._parser.read(config_path)
        self._load_settings()

    def _load_settings(self):
        # Index settings
        self.tile_size = self._parser.getint("index", "tile_size")
        self.max_depth = self._parser.getint("index", "max_depth")

        # Allowed coordinate systems for ingestion
        raw_systems = self._parser.get("index", "coordinate_systems")
        self._allowed_systems = set(raw_systems.split(","))

        # Query settings - distance threshold controls proximity filtering
        self.max_results = self._parser.getint("query", "max_results")
        self.distance_threshold = self._parser.getfloat("query", "distance_threshold")
        self.sort_order = self._parser.get("query", "sort_order")

        # Ingest settings
        self.batch_size = self._parser.getint("ingest", "batch_size")
        self.validate_coords = self._parser.getboolean("ingest", "validate_coords")
        self.skip_duplicates = self._parser.getboolean("ingest", "skip_duplicates")

    def is_system_allowed(self, coord_system):
        """Check if a coordinate system is in the allowed set."""
        return coord_system in self._allowed_systems

    @property
    def allowed_systems(self):
        return self._allowed_systems
