#!/usr/bin/env python3
"""Repair script for spatial index engine. Patches bugs and re-runs."""
import os
import sys


def patch_config_loader():
    """Fix Bug A: whitespace in comma-split coordinate systems list.
    Fix Bug B: wrong config section for distance_threshold."""
    path = "/app/runtime/config_loader.py"
    with open(path, "r") as f:
        content = f.read()

    # Bug A: strip whitespace from comma-separated coordinate systems
    content = content.replace(
        'self._allowed_systems = set(raw_systems.split(","))',
        'self._allowed_systems = set(item.strip() for item in raw_systems.split(","))'
    )

    # Bug B: read distance_threshold from [query.precision] not [query]
    content = content.replace(
        'self.distance_threshold = self._parser.getfloat("query", "distance_threshold")',
        'self.distance_threshold = self._parser.getfloat("query.precision", "distance_threshold")'
    )

    with open(path, "w") as f:
        f.write(content)


def patch_spatial_index():
    """Fix Bug C: bounding box accumulation across batch snapshots.
    Should use assignment (last-write-wins) not addition."""
    path = "/app/runtime/spatial_index.py"
    with open(path, "r") as f:
        content = f.read()

    # Replace the accumulating logic with assignment logic
    old_code = '''                # Accumulate bounds across all batch snapshots
                tile_bounds[tile_key]["min_lat"] += min(tile_bounds[tile_key]["min_lat"], poi["lat"])
                tile_bounds[tile_key]["max_lat"] += max(tile_bounds[tile_key]["max_lat"], poi["lat"])
                tile_bounds[tile_key]["min_lon"] += min(tile_bounds[tile_key]["min_lon"], poi["lon"])
                tile_bounds[tile_key]["max_lon"] += max(tile_bounds[tile_key]["max_lon"], poi["lon"])'''

    new_code = '''                # Update bounds using final values per snapshot
                tile_bounds[tile_key]["min_lat"] = min(tile_bounds[tile_key]["min_lat"], poi["lat"])
                tile_bounds[tile_key]["max_lat"] = max(tile_bounds[tile_key]["max_lat"], poi["lat"])
                tile_bounds[tile_key]["min_lon"] = min(tile_bounds[tile_key]["min_lon"], poi["lon"])
                tile_bounds[tile_key]["max_lon"] = max(tile_bounds[tile_key]["max_lon"], poi["lon"])'''

    content = content.replace(old_code, new_code)

    with open(path, "w") as f:
        f.write(content)


def patch_query_engine():
    """Fix Bug D: add region_id to sort key for deterministic ordering."""
    path = "/app/runtime/query_engine.py"
    with open(path, "r") as f:
        content = f.read()

    # Add region_id to sort key between distance and poi_id
    content = content.replace(
        'scored.sort(key=lambda x: (x["distance_m"], x["poi_id"]))',
        'scored.sort(key=lambda x: (x["distance_m"], x["region_id"], x["poi_id"]))'
    )

    with open(path, "w") as f:
        f.write(content)


def main():
    patch_config_loader()
    patch_spatial_index()
    patch_query_engine()

    # Re-run with fixed code
    sys.path.insert(0, "/app")
    for key in list(sys.modules.keys()):
        if key.startswith("runtime"):
            del sys.modules[key]

    from runtime.run_spatial import main as run_main
    run_main()


if __name__ == "__main__":
    main()
