# Spatial Index Engine — Debugging Task

## Overview

A tile-based spatial indexing engine ingests geospatial Point-of-Interest (POI) data from multiple region files, constructs a hierarchical spatial index with bounding box statistics, and executes nearest-neighbor and range queries against the indexed data. The system processes three geographic regions using different coordinate reference systems.

## System Environment

- **Language**: Python 3.11
- **Runtime**: `/app/runtime/` (source, config, data, output)
- **Global system-wide tooling**: `uv` and `pytest` are available
- **No external dependencies**: uses Python standard library only

## Processing Stages

1. **Configuration Loading** — Reads `/app/runtime/config.ini` to determine allowed coordinate systems, query precision parameters (the `[query.precision]` section provides authoritative distance thresholds), batch sizes, and index depth settings.

2. **Data Ingestion** — Loads POI records from `/app/runtime/data/region_alpha.json`, `/app/runtime/data/region_beta.json`, and `/app/runtime/data/region_gamma.json`. Each region uses a specific coordinate system (wgs84, utm32, mercator respectively). Only POIs with coordinate systems in the configured allowed set are indexed.

3. **Index Construction** — Builds a tile-based spatial tree by inserting filtered POIs. Computes bounding box statistics per tile from batch snapshots using last-write-wins semantics for bound updates.

4. **Query Execution** — Runs predefined queries from `/app/runtime/queries.json`. Nearest-neighbor results are sorted by `(distance_m, region_id, poi_id)` for deterministic ordering. Only results within the precision distance threshold are included.

5. **Output Generation** — Writes `/app/runtime/output/index_summary.json` and `/app/runtime/output/query_results.json`.

## Problem

The engine executes without errors but produces incorrect output:
- Some region data appears to be missing from the index
- Query results include POIs that should be outside the expected proximity range
- Tile bounding box statistics contain geographically impossible coordinate values
- Nearest-neighbor query results show non-deterministic ordering across runs

## Expected Correct Output

When operating correctly:
- All 55 POIs from 3 regions (alpha=20, beta=16, gamma=19) are indexed
- Distance threshold is 50 meters (precision setting)
- Tile bounding boxes have valid geographic coordinates (latitude in [-90, 90])
- Query results are deterministically sorted by distance, then region_id, then poi_id

## Output Schema

### `/app/runtime/output/index_summary.json`

| Field | Type | Description |
|-------|------|-------------|
| `total_pois_indexed` | integer | Total number of POIs successfully ingested |
| `regions_loaded` | array[string] | List of region identifiers that contributed data |
| `coordinate_systems` | array[string] | Configured allowed coordinate systems |
| `tile_count` | integer | Number of spatial tiles created |
| `tile_stats` | array[object] | Per-tile bounding box and count statistics |
| `tile_stats[].tile_key` | string | Tile grid identifier |
| `tile_stats[].bounding_box` | object | Contains min_lat, max_lat, min_lon, max_lon |
| `tile_stats[].bounding_box.min_lat` | float | Minimum latitude in tile |
| `tile_stats[].bounding_box.max_lat` | float | Maximum latitude in tile |
| `tile_stats[].bounding_box.min_lon` | float | Minimum longitude in tile |
| `tile_stats[].bounding_box.max_lon` | float | Maximum longitude in tile |
| `tile_stats[].poi_count` | integer | Number of POIs in tile |

### `/app/runtime/output/query_results.json`

| Field | Type | Description |
|-------|------|-------------|
| `query_count` | integer | Number of queries executed |
| `distance_threshold_m` | float | Maximum distance in meters for nearest queries |
| `results` | array[object] | Query result entries |
| `results[].query_id` | string | Identifier of the executed query |
| `results[].type` | string | Query type: "nearest" or "range" |
| `results[].center` | object | Query center point (nearest queries only) |
| `results[].bounds` | object | Query bounding box (range queries only) |
| `results[].results` | array[object] | Matched POI records |
| `results[].results[].poi_id` | string | POI identifier |
| `results[].results[].name` | string | POI name |
| `results[].results[].region_id` | string | Source region identifier |
| `results[].results[].distance_m` | float | Distance from query point in meters |
| `results[].results[].category` | string | POI category |
| `results[].results[].lat` | float | POI latitude |
| `results[].results[].lon` | float | POI longitude |
| `results[].result_count` | integer | Number of results returned |

## Key Files

| File | Purpose |
|------|---------|
| `/app/runtime/run_spatial.py` | Main entry point orchestrating the full process |
| `/app/runtime/config_loader.py` | Parses config.ini and exposes settings |
| `/app/runtime/config.ini` | Configuration with index, query, and ingest sections |
| `/app/runtime/spatial_index.py` | Tile-based spatial index with bounding box stats |
| `/app/runtime/query_engine.py` | Nearest-neighbor and range query execution |
| `/app/runtime/queries.json` | Predefined query definitions |
| `/app/runtime/data/region_alpha.json` | POI data for alpha region (wgs84) |
| `/app/runtime/data/region_beta.json` | POI data for beta region (utm32) |
| `/app/runtime/data/region_gamma.json` | POI data for gamma region (mercator) |

## Your Task

Identify and fix defects in the runtime source files under `/app/runtime/`. The data files and query definitions are correct — only the Python source code and its interaction with the configuration contain bugs. Focus on:

- How configuration values are parsed and which sections are referenced
- How bounding box statistics are computed across batch iterations
- How query results are ordered for deterministic output
