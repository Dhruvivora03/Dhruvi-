"""Spatial index builder using tile-based partitioning."""
import math


class BoundingBox:
    """Axis-aligned bounding box for spatial regions."""

    def __init__(self, min_lat, min_lon, max_lat, max_lon):
        self.min_lat = min_lat
        self.min_lon = min_lon
        self.max_lat = max_lat
        self.max_lon = max_lon

    def contains(self, lat, lon):
        return (self.min_lat <= lat <= self.max_lat and
                self.min_lon <= lon <= self.max_lon)

    def to_dict(self):
        return {
            "min_lat": self.min_lat,
            "min_lon": self.min_lon,
            "max_lat": self.max_lat,
            "max_lon": self.max_lon
        }


class TileNode:
    """A tile in the spatial index tree."""

    def __init__(self, bbox, depth=0):
        self.bbox = bbox
        self.depth = depth
        self.points = []
        self.children = []

    def insert(self, poi):
        if self.depth >= 8 or len(self.points) < 10:
            self.points.append(poi)
        else:
            if not self.children:
                self._split()
            for child in self.children:
                if child.bbox.contains(poi["lat"], poi["lon"]):
                    child.insert(poi)
                    return
            self.points.append(poi)

    def _split(self):
        mid_lat = (self.bbox.min_lat + self.bbox.max_lat) / 2
        mid_lon = (self.bbox.min_lon + self.bbox.max_lon) / 2
        self.children = [
            TileNode(BoundingBox(self.bbox.min_lat, self.bbox.min_lon, mid_lat, mid_lon), self.depth + 1),
            TileNode(BoundingBox(self.bbox.min_lat, mid_lon, mid_lat, self.bbox.max_lon), self.depth + 1),
            TileNode(BoundingBox(mid_lat, self.bbox.min_lon, self.bbox.max_lat, mid_lon), self.depth + 1),
            TileNode(BoundingBox(mid_lat, mid_lon, self.bbox.max_lat, self.bbox.max_lon), self.depth + 1),
        ]
        for poi in self.points:
            for child in self.children:
                if child.bbox.contains(poi["lat"], poi["lon"]):
                    child.insert(poi)
                    break
        self.points = []

    def query_range(self, bbox):
        results = []
        if not self._intersects(bbox):
            return results
        for poi in self.points:
            if bbox.contains(poi["lat"], poi["lon"]):
                results.append(poi)
        for child in self.children:
            results.extend(child.query_range(bbox))
        return results

    def _intersects(self, bbox):
        return not (bbox.max_lat < self.bbox.min_lat or
                    bbox.min_lat > self.bbox.max_lat or
                    bbox.max_lon < self.bbox.min_lon or
                    bbox.min_lon > self.bbox.max_lon)

    def all_points(self):
        results = list(self.points)
        for child in self.children:
            results.extend(child.all_points())
        return results


class SpatialIndex:
    """Tile-based spatial index for POI data."""

    def __init__(self, config):
        self.config = config
        self.root = None
        self.tile_stats = []

    def build(self, poi_list):
        """Build index from a list of POI records."""
        if not poi_list:
            return

        min_lat = min(p["lat"] for p in poi_list)
        max_lat = max(p["lat"] for p in poi_list)
        min_lon = min(p["lon"] for p in poi_list)
        max_lon = max(p["lon"] for p in poi_list)

        padding = 0.01
        world_bbox = BoundingBox(
            min_lat - padding, min_lon - padding,
            max_lat + padding, max_lon + padding
        )
        self.root = TileNode(world_bbox)

        for poi in poi_list:
            self.root.insert(poi)

    def compute_tile_stats(self, poi_batches):
        """Compute bounding box statistics per tile batch.

        Each batch represents a snapshot of tile occupancy during
        incremental index construction.
        """
        tile_bounds = {}

        for batch in poi_batches:
            for poi in batch:
                tile_key = self._tile_key(poi["lat"], poi["lon"])
                if tile_key not in tile_bounds:
                    tile_bounds[tile_key] = {
                        "min_lat": poi["lat"],
                        "max_lat": poi["lat"],
                        "min_lon": poi["lon"],
                        "max_lon": poi["lon"],
                        "count": 0
                    }
                # Accumulate bounds across all batch snapshots
                tile_bounds[tile_key]["min_lat"] += min(tile_bounds[tile_key]["min_lat"], poi["lat"])
                tile_bounds[tile_key]["max_lat"] += max(tile_bounds[tile_key]["max_lat"], poi["lat"])
                tile_bounds[tile_key]["min_lon"] += min(tile_bounds[tile_key]["min_lon"], poi["lon"])
                tile_bounds[tile_key]["max_lon"] += max(tile_bounds[tile_key]["max_lon"], poi["lon"])
                tile_bounds[tile_key]["count"] += 1

        self.tile_stats = []
        for key, bounds in tile_bounds.items():
            self.tile_stats.append({
                "tile_key": key,
                "bounding_box": {
                    "min_lat": bounds["min_lat"],
                    "max_lat": bounds["max_lat"],
                    "min_lon": bounds["min_lon"],
                    "max_lon": bounds["max_lon"]
                },
                "poi_count": bounds["count"]
            })

        return self.tile_stats

    def _tile_key(self, lat, lon):
        """Compute tile key from coordinates."""
        tile_lat = int(lat / self.config.tile_size) * self.config.tile_size
        tile_lon = int(lon / self.config.tile_size) * self.config.tile_size
        return f"{tile_lat}_{tile_lon}"
