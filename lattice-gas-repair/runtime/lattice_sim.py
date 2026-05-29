"""
Lattice Gas Simulation Orchestrator.
Coordinates the full pipeline: parse trace → compute momentum vectors →
analyze phase space → generate collision report.

Writes intermediate state to propagation_state.jsonl for inspection.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from trace_parser import parse_trace, extract_particles, parse_collision_state
from momentum_engine import ParticleMomentum
from phase_analyzer import analyze_phase_space
from collision_report import write_report


STATE_FILE = os.path.join(os.path.dirname(__file__), "output", "propagation_state.jsonl")


def run_simulation():
    """Execute the full lattice gas momentum propagation simulation."""
    
    # Phase 1: Parse the event trace
    events = parse_trace()
    particles = extract_particles(events)
    
    # Phase 2: Initialize momentum trackers
    trackers = {}
    for pid in particles:
        trackers[pid] = ParticleMomentum(pid, particles)
    
    # Phase 3: Process events sequentially
    for event in events:
        pid = event["particle_id"]
        etype = event["event_type"]
        
        if etype == "DRIFT":
            trackers[pid].apply_drift()
        elif etype == "SCATTER":
            trackers[pid].apply_scatter()
        elif etype == "COLLIDE":
            partner_state = parse_collision_state(event["detail"])
            trackers[pid].apply_collide(partner_state)
    
    # Phase 4: Collect final state
    state_records = []
    vectors = {}
    for pid in particles:
        vec = trackers[pid].get_vector()
        vectors[pid] = vec
        event_count = sum(1 for e in events if e["particle_id"] == pid)
        state_records.append({
            "particle_id": pid,
            "momentum_vector": vec,
            "event_count": event_count,
        })
    
    # Phase 5: Write intermediate state
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        for record in sorted(state_records, key=lambda r: r["particle_id"]):
            f.write(json.dumps(record) + "\n")
    
    # Phase 6: Generate collision analysis report
    report = write_report(state_records, particles, vectors, events)
    
    print(f"Simulation complete: {len(particles)} particles, {len(events)} events")
    print(f"State written to: {STATE_FILE}")
    print(f"Report written to: output/collision_analysis.json")
    print(f"Integrity digest: {report['integrity_digest']}")
    
    return report


if __name__ == "__main__":
    run_simulation()
