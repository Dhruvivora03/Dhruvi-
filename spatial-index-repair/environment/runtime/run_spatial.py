"""Main entry point for the spatial index engine.

Loads POI data from region files, builds a spatial index,
executes predefined queries, and writes results to output files.
"""
import json
import os
import sys

from runtime.config_loader import SpatialConfig
from runtime.spatial_index import SpatialIndex
from runtime.query_engine import QueryEngine


def load_region_data(data_dir, config):
    """Load POI data from all region files, filtering by allowed coordinate systems."""
    all_pois = []
    region_files = sorted([
        f for f in os.listdir(data_dir)
        if f.startswith("region_") and f.endswith(".json")
    ])

    for filename in region_files:
        filepath = os.path.join(data_dir, filename)
        with open(filepath, "r") as f:
            records = json.load(f)

        for record in records:
            if config.is_system_allowed(record["coord_system"]):
                all_pois.append(record)

    return all_pois


def create_batches(pois, batch_size):
    """Split POI list into batches for incremental processing."""
    batches = []
    for i in range(0, len(pois), batch_size):
        batches.append(pois[i:i + batch_size])
    return batches


def main():
    """Run the spatial index engine."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    output_dir = os.path.join(base_dir, "output")
    queries_path = os.path.join(base_dir, "queries.json")

    os.makedirs(output_dir, exist_ok=True)

    # Load configuration
    config = SpatialConfig()

    # Load and filter POI data
    pois = load_region_data(data_dir, config)

    # Create batches for incremental indexing
    batches = create_batches(pois, config.batch_size)

    # Build spatial index
    index = SpatialIndex(config)
    index.build(pois)

    # Compute tile statistics from batch processing
    tile_stats = index.compute_tile_stats(batches)

    # Load and execute queries
    with open(queries_path, "r") as f:
        queries = json.load(f)

    engine = QueryEngine(index, config)
    query_results = engine.execute_queries(queries)

    # Write index summary
    index_summary = {
        "total_pois_indexed": len(pois),
        "regions_loaded": list(set(p["region_id"] for p in pois)),
        "coordinate_systems": list(config.allowed_systems),
        "tile_count": len(tile_stats),
        "tile_stats": tile_stats
    }

    with open(os.path.join(output_dir, "index_summary.json"), "w") as f:
        json.dump(index_summary, f, indent=2)

    # Write query results
    query_output = {
        "query_count": len(query_results),
        "distance_threshold_m": config.distance_threshold,
        "results": query_results
    }

    with open(os.path.join(output_dir, "query_results.json"), "w") as f:
        json.dump(query_output, f, indent=2)


if __name__ == "__main__":
    main()
