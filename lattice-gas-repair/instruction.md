# Lattice Gas Momentum Propagation — Debugging Task

## Overview

A lattice gas automaton simulation processes particle interaction events from a trace log and computes momentum propagation vectors, phase-space trajectory analysis, and a collision report. The simulation produces incorrect results — some computed values are wrong and the final integrity digest does not match the expected value.

## System Architecture

The simulation pipeline consists of 5 Python modules:

1. **`/app/runtime/trace_parser.py`** — Parses the arrow-separated event trace log. **This file is correct.**
2. **`/app/runtime/momentum_engine.py`** — Computes per-particle momentum vectors from events. **Contains a bug.**
3. **`/app/runtime/phase_analyzer.py`** — Classifies particle pair relationships and computes evolution priority. **Contains bugs.**
4. **`/app/runtime/collision_report.py`** — Generates the final JSON report with digests. **Contains a bug (cascading from phase_analyzer).**
5. **`/app/runtime/lattice_sim.py`** — Orchestrates the full pipeline. **This file is correct.**

## Input Data

The trace log (`/app/runtime/lattice_events.log`) records 45 events across 7 particles in arrow-separated format:

```
SEQ -> PARTICLE_ID -> EVENT_TYPE -> DETAIL
```

Event types:
- `DRIFT`: linear momentum gain (+1 to particle's own component)
- `SCATTER`: angular redistribution (+2 to particle's own component)
- `COLLIDE`: momentum exchange with collision partner (synchronize knowledge)

## Expected Output

The simulation writes two output files:

### `/app/runtime/output/propagation_state.jsonl`
One JSON record per line, per particle:
```json
{"particle_id": "particle_alpha", "momentum_vector": [...], "event_count": 9}
```

### `/app/runtime/output/collision_analysis.json`
```json
{
  "simulation": "lattice_gas_momentum_propagation",
  "particle_count": 7,
  "total_events": 45,
  "particles": [...],
  "phase_analysis": {
    "disjoint_pair_count": <integer>,
    "disjoint_pairs": [...],
    "evolution_priority": [...]
  },
  "pair_classifications": [...],
  "integrity_digest": "<16-char hex>"
}
```

## Observed Symptoms

1. **Momentum values are slightly low** — particles that participate in COLLIDE events have total momentum sums that are each off by exactly 1 per collision. For example, `particle_beta` (1 collision) shows own-component = 9 instead of the expected 10.

2. **No disjoint pairs detected** — the phase analysis reports 0 disjoint trajectory pairs, but with 7 particles each having a uniquely dominant dimension, most or all pairs should be classified as disjoint.

3. **Evolution priority follows event sequence** — the priority ordering appears to simply reflect the temporal order of last events rather than a physically meaningful criterion.

4. **Integrity digest mismatch** — the final digest is `3c7fdf99352ef1a5` instead of the expected `abda7f2fced6d78c`.

## Files Known to be Correct

- `/app/runtime/trace_parser.py` — Parsing logic is verified correct
- `/app/runtime/lattice_sim.py` — Orchestration logic is verified correct
- `/app/runtime/lattice_events.log` — Input data is verified correct

## Files Containing Bugs

- `/app/runtime/momentum_engine.py` — Momentum computation issue
- `/app/runtime/phase_analyzer.py` — Classification and ordering issues
- `/app/runtime/collision_report.py` — Cascading issue from analyzer

## Repair Goal

Fix the bugs so that all 14 verification tests pass and the integrity digest matches `abda7f2fced6d78c`.
