"""Query engine for spatial index lookups."""
import math


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance in meters between two points."""
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (math.sin(dphi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


class QueryEngine:
    """Executes spatial queries against the index."""

    def __init__(self, spatial_index, config):
        self.index = spatial_index
        self.config = config

    def nearest_neighbors(self, query_lat, query_lon, limit=None):
        """Find nearest POIs to a query point within distance threshold.

        Results are sorted by distance ascending. For equal distances,
        results are ordered by poi_id for deterministic output.
        """
        if limit is None:
            limit = self.config.max_results

        all_points = self.index.root.all_points()
        scored = []

        for poi in all_points:
            dist = haversine_distance(query_lat, query_lon, poi["lat"], poi["lon"])
            if dist <= self.config.distance_threshold:
                scored.append({
                    "poi_id": poi["poi_id"],
                    "name": poi["name"],
                    "region_id": poi["region_id"],
                    "distance_m": round(dist, 2),
                    "category": poi["category"],
                    "lat": poi["lat"],
                    "lon": poi["lon"]
                })

        # Note: seq/poi_id is local to each region, ties need region context
        scored.sort(key=lambda x: (x["distance_m"], x["poi_id"]))

        return scored[:limit]

    def range_query(self, min_lat, min_lon, max_lat, max_lon):
        """Find all POIs within a bounding box."""
        from runtime.spatial_index import BoundingBox
        bbox = BoundingBox(min_lat, min_lon, max_lat, max_lon)
        results = self.index.root.query_range(bbox)
        return [{
            "poi_id": p["poi_id"],
            "name": p["name"],
            "region_id": p["region_id"],
            "lat": p["lat"],
            "lon": p["lon"],
            "category": p["category"]
        } for p in results]

    def execute_queries(self, queries):
        """Execute a batch of queries and return results."""
        results = []
        for q in queries:
            if q["type"] == "nearest":
                hits = self.nearest_neighbors(q["lat"], q["lon"], q.get("limit"))
                results.append({
                    "query_id": q["query_id"],
                    "type": "nearest",
                    "center": {"lat": q["lat"], "lon": q["lon"]},
                    "results": hits,
                    "result_count": len(hits)
                })
            elif q["type"] == "range":
                hits = self.range_query(
                    q["min_lat"], q["min_lon"],
                    q["max_lat"], q["max_lon"]
                )
                results.append({
                    "query_id": q["query_id"],
                    "type": "range",
                    "bounds": {
                        "min_lat": q["min_lat"],
                        "min_lon": q["min_lon"],
                        "max_lat": q["max_lat"],
                        "max_lon": q["max_lon"]
                    },
                    "results": hits,
                    "result_count": len(hits)
                })
        return results
