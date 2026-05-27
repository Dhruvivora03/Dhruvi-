"""Tests for the spatial index engine output validation."""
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

    def test_index_summary_file_exists(self):
        """The engine must produce an index_summary.json output file."""
        path = os.path.join(OUTPUT_DIR, "index_summary.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )

    def test_query_results_file_exists(self):
        """The engine must produce a query_results.json output file."""
        path = os.path.join(OUTPUT_DIR, "query_results.json")
        assert os.path.isfile(path), (
            f"Expected output file not found: {path}"
        )


class TestBasicStructure:
    """Verify output files have correct top-level structure."""

    def test_index_summary_has_required_fields(self):
        """index_summary.json must contain total_pois_indexed, regions_loaded,
        coordinate_systems, tile_count, and tile_stats fields."""
        data = load_json("index_summary.json")
        required_fields = [
            "total_pois_indexed", "regions_loaded",
            "coordinate_systems", "tile_count", "tile_stats"
        ]
        for field in required_fields:
            assert field in data, (
                f"Missing required field '{field}' in index_summary.json"
            )

    def test_query_results_has_required_fields(self):
        """query_results.json must contain query_count, distance_threshold_m,
        and results fields."""
        data = load_json("query_results.json")
        required_fields = ["query_count", "distance_threshold_m", "results"]
        for field in required_fields:
            assert field in data, (
                f"Missing required field '{field}' in query_results.json"
            )


# ============================================================
# MEDIUM TESTS (3) - require 1-2 bug fixes each
# ============================================================

class TestCoordinateSystemIngestion:
    """Verify correct coordinate system filtering during ingestion."""

    def test_all_coordinate_systems_indexed(self):
        """All three regions (alpha=wgs84, beta=utm32, gamma=mercator) must
        be ingested. The index should contain POIs from all valid coordinate
        systems listed in the configuration.

        Bug hint: check how coordinate_systems list is parsed in
        /app/runtime/config_loader.py - whitespace handling matters."""
        data = load_json("index_summary.json")
        regions = set(data["regions_loaded"])
        assert "gamma" in regions, (
            "Region 'gamma' (mercator) was not indexed. "
            "Check coordinate system filtering in /app/runtime/config_loader.py - "
            "verify the comma-separated list parsing strips whitespace."
        )
        assert len(regions) == 3, (
            f"Expected 3 regions indexed, got {len(regions)}: {regions}"
        )

    def test_total_poi_count_includes_all_regions(self):
        """Total POI count must include records from all 3 region files.
        alpha=20, beta=16, gamma=19 -> total=55."""
        data = load_json("index_summary.json")
        assert data["total_pois_indexed"] == 55, (
            f"Expected 55 total POIs (20+16+19), got {data['total_pois_indexed']}. "
            "Some region data may be filtered incorrectly."
        )


class TestDistanceThreshold:
    """Verify query engine uses correct precision distance threshold."""

    def test_query_uses_precise_distance_threshold(self):
        """The distance_threshold_m in query output must be 50 meters
        (from [query.precision] section), not 500 meters (from [query] section).

        The precise configuration section overrides the general query section
        for distance-sensitive operations."""
        data = load_json("query_results.json")
        assert data["distance_threshold_m"] == 50.0, (
            f"Expected distance_threshold_m=50.0 (from [query.precision]), "
            f"got {data['distance_threshold_m']}. "
            "Check which config section is read in /app/runtime/config_loader.py."
        )


# ============================================================
# HARD TESTS (3) - require 3-4 bug fixes together
# ============================================================

class TestTileStatistics:
    """Verify tile bounding box computation is correct."""

    def test_tile_bounding_boxes_are_valid(self):
        """Tile bounding boxes must have min_lat <= max_lat and
        min_lon <= max_lon. Accumulation errors would produce invalid
        bounds where coordinates exceed normal geographic ranges.

        Each tile snapshot should use last-write-wins semantics for
        bounding box computation, not cumulative addition."""
        data = load_json("index_summary.json")
        for tile in data["tile_stats"]:
            bb = tile["bounding_box"]
            assert bb["min_lat"] <= bb["max_lat"], (
                f"Tile {tile['tile_key']}: min_lat ({bb['min_lat']}) > "
                f"max_lat ({bb['max_lat']}). "
                "Check bounding box accumulation logic in "
                "/app/runtime/spatial_index.py compute_tile_stats method - "
                "bounds should not be summed across batch snapshots."
            )
            assert bb["min_lon"] <= bb["max_lon"], (
                f"Tile {tile['tile_key']}: min_lon ({bb['min_lon']}) > "
                f"max_lon ({bb['max_lon']}). "
                "Check bounding box accumulation in /app/runtime/spatial_index.py."
            )
            # Valid geographic range check
            assert -90 <= bb["min_lat"] <= 90, (
                f"Tile {tile['tile_key']}: min_lat={bb['min_lat']} outside "
                f"valid range [-90, 90]. Bounding box values are being accumulated "
                f"instead of assigned."
            )
            assert -90 <= bb["max_lat"] <= 90, (
                f"Tile {tile['tile_key']}: max_lat={bb['max_lat']} outside "
                f"valid range [-90, 90]."
            )

    def test_tile_count_reflects_all_regions(self):
        """When all coordinate systems are properly ingested,
        tile_count must reflect geographic spread across multiple regions.
        With regions on different continents, expect at least 2 distinct tiles."""
        data = load_json("index_summary.json")
        assert data["tile_count"] >= 2, (
            f"Expected at least 2 tiles (regions span multiple grid cells), "
            f"got {data['tile_count']}. Ensure all regions are being indexed."
        )


class TestQueryResultOrdering:
    """Verify deterministic ordering of query results."""

    def test_nearest_query_deterministic_ordering(self):
        """Nearest-neighbor query results must be sorted by
        (distance_m, region_id, poi_id) for deterministic output.

        When two POIs have equal distances, region_id must break the tie
        before poi_id. Check sort key in /app/runtime/query_engine.py
        nearest_neighbors method."""
        data = load_json("query_results.json")
        nearest_queries = [r for r in data["results"] if r["type"] == "nearest"]

        for query_result in nearest_queries:
            results = query_result["results"]
            if len(results) < 2:
                continue
            for i in range(len(results) - 1):
                curr = results[i]
                nxt = results[i + 1]
                curr_key = (curr["distance_m"], curr["region_id"], curr["poi_id"])
                nxt_key = (nxt["distance_m"], nxt["region_id"], nxt["poi_id"])
                assert curr_key <= nxt_key, (
                    f"Query {query_result['query_id']}: results not in "
                    f"deterministic order at position {i}. "
                    f"Got ({curr['distance_m']}, {curr['region_id']}, {curr['poi_id']}) "
                    f"before ({nxt['distance_m']}, {nxt['region_id']}, {nxt['poi_id']}). "
                    f"Sort key must include region_id for tiebreaking - "
                    f"check /app/runtime/query_engine.py nearest_neighbors sort."
                )

    def test_nearest_results_within_threshold(self):
        """All nearest-neighbor results must have distance_m <= 50.0
        (the precise threshold). Results beyond threshold indicate
        the wrong configuration section is being read.

        This requires both correct distance threshold (50m from
        [query.precision]) and all regions indexed (including gamma)."""
        data = load_json("query_results.json")
        threshold = 50.0
        nearest_queries = [r for r in data["results"] if r["type"] == "nearest"]

        for query_result in nearest_queries:
            for hit in query_result["results"]:
                assert hit["distance_m"] <= threshold, (
                    f"Query {query_result['query_id']}: result {hit['poi_id']} "
                    f"has distance {hit['distance_m']}m which exceeds threshold "
                    f"of {threshold}m. Verify distance_threshold comes from "
                    f"[query.precision] section (50m) not [query] section (500m)."
                )
